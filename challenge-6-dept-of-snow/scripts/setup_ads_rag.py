"""Uploads ADS policy HTML docs to GCS and provisions the Vertex AI Search datastore."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud import discoveryengine_v1 as discoveryengine
from google.cloud import storage

DEFAULT_PROJECT = "qwiklabs-gcp-04-7e3f04f32ddc"
DEFAULT_LOCATION = "global"
DEFAULT_DATA_STORE_ID = "ads-policy-ds"
DEFAULT_ENGINE_ID = "ads-policy-engine"


def upload_policies_to_gcs(project_id: str, bucket_name: str, policy_dir: Path) -> str:
    """Create the GCS bucket if needed and upload HTML policy files."""
    client = storage.Client(
        project=project_id,
        client_options=ClientOptions(quota_project_id=project_id),
    )
    bucket = client.bucket(bucket_name)
    if not bucket.exists():
        print(f"[gcs] Creating bucket gs://{bucket_name}...")
        bucket = client.create_bucket(bucket, location="US")
        bucket.iam_configuration.uniform_bucket_level_access_enabled = True
        bucket.patch()
    else:
        print(f"[gcs] Using existing bucket gs://{bucket_name}")

    html_files = sorted(policy_dir.glob("*.html"))
    for path in html_files:
        blob = bucket.blob(path.name)
        blob.upload_from_filename(str(path), content_type="text/html")
        print(f"[gcs] Uploaded gs://{bucket_name}/{path.name}")

    return f"gs://{bucket_name}/*.html"


def provision_datastore(
    project_id: str,
    location: str,
    data_store_id: str,
    engine_id: str,
    gcs_uri_pattern: str,
) -> str:
    """Create Discovery Engine Data Store + Search Engine and import GCS documents."""
    opts_kwargs: dict[str, str] = {"quota_project_id": project_id}
    if location != "global":
        opts_kwargs["api_endpoint"] = f"{location}-discoveryengine.googleapis.com"
    client_options = ClientOptions(**opts_kwargs)

    ds_client = discoveryengine.DataStoreServiceClient(client_options=client_options)
    collection_parent = ds_client.collection_path(
        project=project_id, location=location, collection="default_collection"
    )
    ds_name = ds_client.data_store_path(
        project=project_id, location=location, data_store=data_store_id
    )

    try:
        ds_client.get_data_store(name=ds_name)
        print(f"[datastore] Existing Data Store found: {ds_name}")
    except NotFound:
        print(f"[datastore] Creating Data Store '{data_store_id}'...")
        data_store = discoveryengine.DataStore(
            display_name="ADS Storm Response Policy Knowledge Base",
            industry_vertical=discoveryengine.IndustryVertical.GENERIC,
            solution_types=[discoveryengine.SolutionType.SOLUTION_TYPE_SEARCH],
            content_config=discoveryengine.DataStore.ContentConfig.CONTENT_REQUIRED,
            document_processing_config=discoveryengine.DocumentProcessingConfig(
                chunking_config=discoveryengine.DocumentProcessingConfig.ChunkingConfig(
                    layout_based_chunking_config=(
                        discoveryengine.DocumentProcessingConfig.ChunkingConfig.LayoutBasedChunkingConfig(
                            chunk_size=500,
                            include_ancestor_headings=True,
                        )
                    )
                ),
                default_parsing_config=discoveryengine.DocumentProcessingConfig.ParsingConfig(
                    layout_parsing_config=(
                        discoveryengine.DocumentProcessingConfig.ParsingConfig.LayoutParsingConfig()
                    )
                ),
            ),
        )
        op = ds_client.create_data_store(
            parent=collection_parent,
            data_store=data_store,
            data_store_id=data_store_id,
        )
        op.result(timeout=600)
        print(f"[datastore] Created Data Store: {ds_name}")

    doc_client = discoveryengine.DocumentServiceClient(client_options=client_options)
    branch_parent = doc_client.branch_path(
        project=project_id,
        location=location,
        data_store=data_store_id,
        branch="default_branch",
    )
    print(f"[import] Importing {gcs_uri_pattern} into {branch_parent}...")
    import_op = doc_client.import_documents(
        request=discoveryengine.ImportDocumentsRequest(
            parent=branch_parent,
            gcs_source=discoveryengine.GcsSource(
                input_uris=[gcs_uri_pattern],
                data_schema="content",
            ),
            reconciliation_mode=discoveryengine.ImportDocumentsRequest.ReconciliationMode.FULL,
        )
    )
    import_op.result(timeout=900)
    meta = discoveryengine.ImportDocumentsMetadata(import_op.metadata)
    print(f"[import] Completed: success={meta.success_count}, failure={meta.failure_count}")

    engine_client = discoveryengine.EngineServiceClient(client_options=client_options)
    engine_name = f"{collection_parent}/engines/{engine_id}"
    try:
        engine_client.get_engine(name=engine_name)
        print(f"[engine] Existing Search Engine found: {engine_name}")
    except NotFound:
        print(f"[engine] Creating Search Engine '{engine_id}'...")
        engine = discoveryengine.Engine(
            display_name="ADS Policy Search App",
            solution_type=discoveryengine.SolutionType.SOLUTION_TYPE_SEARCH,
            industry_vertical=discoveryengine.IndustryVertical.GENERIC,
            data_store_ids=[data_store_id],
            search_engine_config=discoveryengine.Engine.SearchEngineConfig(
                search_tier=discoveryengine.SearchTier.SEARCH_TIER_ENTERPRISE,
                search_add_ons=[discoveryengine.SearchAddOn.SEARCH_ADD_ON_LLM],
            ),
        )
        try:
            eng_op = engine_client.create_engine(
                parent=collection_parent, engine=engine, engine_id=engine_id
            )
            eng_op.result(timeout=600)
            print(f"[engine] Created Search Engine: {engine_name}")
        except AlreadyExists:
            print(f"[engine] Search Engine already exists: {engine_name}")

    full_path = (
        f"projects/{project_id}/locations/{location}"
        f"/collections/default_collection/dataStores/{data_store_id}"
    )
    print(f"DATA_STORE_PATH={full_path}")
    return full_path


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Provision ADS Policy RAG datastore.")
    parser.add_argument("--project", default=os.getenv("GOOGLE_CLOUD_PROJECT", DEFAULT_PROJECT))
    parser.add_argument("--location", default=os.getenv("DATA_STORE_REGION", DEFAULT_LOCATION))
    parser.add_argument("--data-store-id", default=os.getenv("DATA_STORE_ID", DEFAULT_DATA_STORE_ID))
    parser.add_argument("--engine-id", default=DEFAULT_ENGINE_ID)
    args = parser.parse_args()

    os.environ.setdefault("GOOGLE_CLOUD_QUOTA_PROJECT", args.project)
    bucket_name = f"{args.project}-ads-policies"
    policy_dir = Path(__file__).resolve().parent.parent / "data" / "policies"

    gcs_pattern = upload_policies_to_gcs(args.project, bucket_name, policy_dir)
    provision_datastore(
        project_id=args.project,
        location=args.location,
        data_store_id=args.data_store_id,
        engine_id=args.engine_id,
        gcs_uri_pattern=gcs_pattern,
    )


if __name__ == "__main__":
    main()
