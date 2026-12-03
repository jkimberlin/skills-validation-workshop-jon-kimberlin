# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Generates synthetic Cymbal Cloud internal documents via Gemini and sets up Vertex AI Search.

Workflow:
1. Uses Gemini (`gemini-3.8-flash`) on Vertex AI to generate four detailed synthetic
   internal documents for Cymbal Cloud (HR & PTO policy, IT Security & Access policy,
   Product FAQs & SLAs, and Expense & Travel policy), saved locally under `data/`.
2. Creates (if not already present) a Cloud Storage bucket and uploads the documents.
3. Creates (if not already present) an unstructured Vertex AI Search / AI Applications
   (Discovery Engine) Data Store with layout-based chunking enabled and a Search Engine app.
4. Imports the documents from GCS into the Data Store (`reconciliation_mode=FULL`)
   and waits for indexing to complete.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud import discoveryengine_v1 as discoveryengine
from google.cloud import storage

DEFAULT_PROJECT = "qwiklabs-gcp-04-5183a9560cdd"
DEFAULT_LOCATION = "global"
DEFAULT_MODEL = "gemini-3.8-flash"
DEFAULT_DATA_STORE_ID = "cymbal-cloud-kb-ds"
DEFAULT_ENGINE_ID = "cymbal-cloud-kb-engine"

DOCUMENT_SPECS = [
    {
        "filename": "cymbal-cloud-hr-and-pto-policy.html",
        "title": "Cymbal Cloud HR, PTO, and Employee Benefits Policy (2026)",
        "prompt": """Create an authoritative internal corporate policy document in clean semantic HTML (with <h1>, <h2>, <h3>, <p>, <ul>, and <table> tags) titled "Cymbal Cloud HR, PTO, and Employee Benefits Policy (Effective 2026)".
Include exact, concrete facts so an internal RAG assistant can answer specific employee questions unambiguously:
- Company name: Cymbal Cloud, Inc. (headquartered in Austin, TX with hubs in Seattle and Dublin; internal HR portal code: PeopleHub-CC).
- Flexible PTO & Minimum Recharge Rule: Salaried employees receive 24 days of accrued PTO per year plus a mandatory "Minimum Recharge" floor of 10 PTO days per year; up to 8 unused days roll over on January 1.
- Cymbal Recharge Week: Company-wide paid shutdown during the first full week of August every year.
- Parental Leave: 20 weeks fully paid parental leave for all birth, adoptive, or foster parents (usable within 12 months).
- Remote & Home-Office Stipend: One-time $1,250 USD "Workspace Launch" stipend for new hires plus $125/month recurring remote connectivity allowance.
- Learning & Certification Budget: $3,500 USD per calendar year per employee (pre-approved by manager via PeopleHub-CC for amounts over $750).
- Sabbatical Program: 4 weeks fully paid sabbatical after every 5 years of continuous full-time tenure.""",
    },
    {
        "filename": "cymbal-cloud-it-security-and-access-policy.html",
        "title": "Cymbal Cloud IT Security, Zero-Trust, and Access Control Policy",
        "prompt": """Create an authoritative internal IT security policy document in clean semantic HTML (with <h1>, <h2>, <h3>, <p>, <ul>, and <table> tags) titled "Cymbal Cloud IT Security, Zero-Trust, and Access Control Policy (Policy ID: SEC-402)".
Include exact, concrete internal rules:
- Authentication & Hardware Keys: Phishing-resistant MFA using dual FIDO2 hardware security keys (YubiKey 5 Series issued by IT) is mandatory for all employees and contractors; SMS and TOTP authenticator apps are prohibited.
- Zero-Trust Network Access: Traditional VPN is retired; all internal tools use "CymbalGate" Zero-Trust proxy requiring device posture score >= 90 and CrowdStrike sensor active.
- Credential & API Key Rotation: Service account keys are disabled by default in favor of Workload Identity Federation. Any exception developer API keys must be rotated every 45 days and expire automatically at 60 days.
- SSH & Production Access: Direct SSH to production nodes is prohibited; engineers request ephemeral 2-hour JIT (Just-In-Time) access via "AccessBroker" with peer approval.
- Security Incident Response SLAs: SEV-1 (active breach or customer data exposure) must be reported to `#sec-incident-hotline` within 15 minutes; SEV-2 within 2 hours; SEV-3 within 24 hours.
- Approved Generative AI Tools: Internal "CymbalAssist" and enterprise Vertex AI workspaces are approved for confidential code/data; pasting customer PII or production secrets into unapproved consumer AI tools is strictly prohibited.""",
    },
    {
        "filename": "cymbal-cloud-product-faqs-and-slas.html",
        "title": "Cymbal Cloud Product Suite FAQs, Pricing Tiers, and Support SLAs",
        "prompt": """Create an authoritative internal & support reference document in clean semantic HTML (with <h1>, <h2>, <h3>, <p>, <ul>, and <table> tags) titled "Cymbal Cloud Product Suite FAQs, Pricing Tiers, and Support SLAs".
Include exact details about Cymbal Cloud's three flagship SaaS products (these are fictional internal Cymbal Cloud products):
1. CymbalPulse (Real-Time Observability & APM):
   - Ingests metrics, logs, and OpenTelemetry traces; default hot retention is 30 days (extendable to 400 days in ColdArchive).
   - Alert evaluation latency target: sub-5 seconds.
2. CymbalVault (Managed Zero-Knowledge Secrets & KMS):
   - FIPS 140-3 Level 3 HSM-backed secret storage with automatic dynamic credential leasing.
   - Rate limit: 25,000 secret reads/second per tenant region (burstable to 50,000/sec on Enterprise Plus).
3. CymbalMesh (Multi-Cloud Service Mesh & API Edge):
   - mTLS everywhere, automatic canary rollouts, and WebAssembly (Wasm) edge filters.
Include a Support & Uptime SLA table across three tiers:
- Launch Tier ($499/mo base): 99.9% monthly uptime SLA; P1 support response within 4 business hours.
- Scale Tier ($2,400/mo base): 99.95% monthly uptime SLA; 24/7 P1 support response within 30 minutes; 10% service credit if SLA missed.
- Enterprise Plus (Custom annual contract, $8,500/mo minimum): 99.99% monthly uptime SLA; 24/7 P1 response within 15 minutes with dedicated TAM; 25% service credit if monthly uptime drops below 99.90%.""",
    },
    {
        "filename": "cymbal-cloud-expense-and-travel-policy.html",
        "title": "Cymbal Cloud Global Travel and Expense Reimbursement Policy",
        "prompt": """Create an authoritative internal finance policy document in clean semantic HTML (with <h1>, <h2>, <h3>, <p>, <ul>, and <table> tags) titled "Cymbal Cloud Global Travel and Expense Reimbursement Policy (Policy ID: FIN-210)".
Include exact numbers and rules:
- Expense Platform: Submit all expenses in "CymbalSpend" within 30 calendar days of transaction; itemized receipts required for any single expense over $35 USD.
- Meal Per-Diem Caps (when traveling on company business): $85/day for Tier-1 metro cities (San Francisco, New York, London, Tokyo, Zurich) and $65/day for all other locations.
- Airfare Rules: Economy class for flights under 6 hours scheduled block time; Premium Economy permitted for flights 6 to 9 hours; Business Class permitted only for international flights exceeding 9 hours continuously or VP+ approval. Bookings must be made at least 14 days in advance when possible.
- Lodging Caps: Up to $325/night (before taxes) in Tier-1 cities and $225/night elsewhere.
- Approval Thresholds: Expenses up to $1,500 require direct manager approval; $1,501 to $10,000 require Director approval; over $10,000 requires VP of Finance sign-off.""",
    },
]


def generate_synthetic_docs(
    project_id: str,
    location: str,
    model_name: str,
    output_dir: Path,
    force_regenerate: bool = False,
) -> list[Path]:
    """Generate synthetic Cymbal Cloud HTML policy/FAQ documents using Gemini."""
    output_dir.mkdir(parents=True, exist_ok=True)
    client = genai.Client(vertexai=True, project=project_id, location=location)

    generated_files: list[Path] = []
    for spec in DOCUMENT_SPECS:
        target = output_dir / spec["filename"]
        if target.exists() and not force_regenerate:
            print(f"[skip] Existing synthetic doc found: {target.name}")
            generated_files.append(target)
            continue

        print(f"[gemini] Generating {spec['filename']} using {model_name}...")
        response = client.models.generate_content(
            model=model_name,
            contents=(
                f"{spec['prompt']}\n\n"
                "Return ONLY valid HTML starting with <!DOCTYPE html> and no markdown code fences."
            ),
        )
        html_text = (response.text or "").strip()
        if html_text.startswith("```"):
            lines = html_text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            html_text = "\n".join(lines).strip()

        target.write_text(html_text + "\n", encoding="utf-8")
        print(f"[saved] {target} ({len(html_text)} chars)")
        generated_files.append(target)

    return generated_files


def upload_to_gcs(
    project_id: str,
    bucket_name: str,
    files: list[Path],
    bucket_location: str = "US",
) -> str:
    """Create the GCS bucket if needed and upload synthetic corpus files."""
    storage_client = storage.Client(project=project_id)
    bucket = storage_client.bucket(bucket_name)
    if not bucket.exists():
        print(f"[gcs] Creating bucket gs://{bucket_name} in {bucket_location}...")
        bucket = storage_client.create_bucket(bucket, location=bucket_location)
        bucket.iam_configuration.uniform_bucket_level_access_enabled = True
        bucket.patch()
    else:
        print(f"[gcs] Using existing bucket gs://{bucket_name}")

    for file_path in files:
        blob = bucket.blob(file_path.name)
        blob.upload_from_filename(str(file_path), content_type="text/html")
        print(f"[gcs] Uploaded gs://{bucket_name}/{file_path.name}")

    return f"gs://{bucket_name}/*.html"


def ensure_datastore_and_import(
    project_id: str,
    location: str,
    data_store_id: str,
    engine_id: str,
    gcs_uri_pattern: str,
) -> str:
    """Create the Discovery Engine Data Store + Engine if needed and import GCS docs."""
    client_options = (
        ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")
        if location != "global"
        else None
    )

    ds_client = discoveryengine.DataStoreServiceClient(client_options=client_options)
    collection_parent = ds_client.collection_path(
        project=project_id,
        location=location,
        collection="default_collection",
    )
    ds_name = ds_client.data_store_path(
        project=project_id,
        location=location,
        data_store=data_store_id,
    )

    try:
        ds_client.get_data_store(name=ds_name)
        print(f"[datastore] Existing Data Store found: {ds_name}")
    except NotFound:
        print(f"[datastore] Creating Data Store '{data_store_id}' in {location}...")
        data_store = discoveryengine.DataStore(
            display_name="Cymbal Cloud Internal Knowledge Base",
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
        operation = ds_client.create_data_store(
            parent=collection_parent,
            data_store=data_store,
            data_store_id=data_store_id,
        )
        created = operation.result(timeout=600)
        print(f"[datastore] Created Data Store: {created.name}")

    # Import unstructured HTML documents from GCS
    doc_client = discoveryengine.DocumentServiceClient(client_options=client_options)
    branch_parent = doc_client.branch_path(
        project=project_id,
        location=location,
        data_store=data_store_id,
        branch="default_branch",
    )
    print(f"[import] Importing {gcs_uri_pattern} into {branch_parent}...")
    import_request = discoveryengine.ImportDocumentsRequest(
        parent=branch_parent,
        gcs_source=discoveryengine.GcsSource(
            input_uris=[gcs_uri_pattern],
            data_schema="content",
        ),
        reconciliation_mode=discoveryengine.ImportDocumentsRequest.ReconciliationMode.FULL,
    )
    import_op = doc_client.import_documents(request=import_request)
    print(f"[import] Waiting for LRO: {import_op.operation.name}")
    import_response = import_op.result(timeout=900)
    import_metadata = discoveryengine.ImportDocumentsMetadata(import_op.metadata)
    print(
        f"[import] Completed: success={import_metadata.success_count}, "
        f"failure={import_metadata.failure_count}"
    )
    if import_response.error_samples:
        print(f"[import] Error samples: {import_response.error_samples}")

    # Create a Search Engine app attached to the datastore (AI Applications app)
    engine_client = discoveryengine.EngineServiceClient(client_options=client_options)
    engine_name = f"{collection_parent}/engines/{engine_id}"
    try:
        engine_client.get_engine(name=engine_name)
        print(f"[engine] Existing Search Engine found: {engine_name}")
    except NotFound:
        print(f"[engine] Creating Search Engine '{engine_id}'...")
        engine = discoveryengine.Engine(
            display_name="Cymbal Cloud Enterprise Search App",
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
                parent=collection_parent,
                engine=engine,
                engine_id=engine_id,
            )
            eng_op.result(timeout=600)
            print(f"[engine] Created Search Engine: {engine_name}")
        except AlreadyExists:
            print(f"[engine] Search Engine already exists: {engine_name}")

    full_ds_path = (
        f"projects/{project_id}/locations/{location}"
        f"/collections/default_collection/dataStores/{data_store_id}"
    )
    print(f"\nDATA_STORE_PATH={full_ds_path}")
    return full_ds_path


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Generate synthetic Cymbal Cloud data with Gemini and provision Vertex AI Search."
    )
    parser.add_argument("--project", default=DEFAULT_PROJECT)
    parser.add_argument("--location", default=DEFAULT_LOCATION)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--data-store-id", default=DEFAULT_DATA_STORE_ID)
    parser.add_argument("--engine-id", default=DEFAULT_ENGINE_ID)
    parser.add_argument(
        "--bucket",
        default=f"{DEFAULT_PROJECT}-cymbal-rag-docs",
    )
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parent.parent / "data"),
    )
    parser.add_argument("--force-regenerate", action="store_true")
    args = parser.parse_args()

    files = generate_synthetic_docs(
        project_id=args.project,
        location=args.location,
        model_name=args.model,
        output_dir=Path(args.output_dir),
        force_regenerate=args.force_regenerate,
    )
    gcs_pattern = upload_to_gcs(
        project_id=args.project,
        bucket_name=args.bucket,
        files=files,
    )
    ensure_datastore_and_import(
        project_id=args.project,
        location=args.location,
        data_store_id=args.data_store_id,
        engine_id=args.engine_id,
        gcs_uri_pattern=gcs_pattern,
    )


if __name__ == "__main__":
    main()
