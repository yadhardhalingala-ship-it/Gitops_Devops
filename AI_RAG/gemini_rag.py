import os

from dotenv import load_dotenv



import json
from langchain_google_genai import ChatGoogleGenerativeAI
from AI_RAG.rag_pipeline import (load_runbook,split_documents,create_embeddings,create_vector_store,retrieve_documents)

load_dotenv()


API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL","gemini-3.1-flash")


if not API_KEY:
    raise ValueError("Gemini api key not loaded")

llm = ChatGoogleGenerativeAI(
    model=MODEL,
    google_api_key=API_KEY,
    temperature=0.2,
    timeout=120,
    max_retries=0
)

# Initialize existing RAG pipeline
documents = load_runbook()
chunks = split_documents(documents)
embeddings = create_embeddings()
vector_store = create_vector_store(chunks, embeddings)

def analyze_incident(incident_package,retrieve_context):

    incident=incident_package["incident_data"]
    ansible = incident_package["ansible_execution"]
    kubernetes = incident_package["kubernetes_evidence"]

    query = f"""
    Kubernetes pod restart troubleshooting.
    Incident type: {incident.get('incident_type')}
    Pod: {incident.get('pod_name')}
    Namespace: {incident.get('namespace')}
    Restart count: {incident.get('restart_count')}
    Ansible status: {ansible.get('status')}
    Kubernetes diagnostics: {json.dumps(kubernetes.get('diagnostics', {}))}
    """



    # reterive relevant documents from stored vectors

    results = retrieve_documents(vector_store,query)

    r_content = "\n\n".join(retrieve_context)

     # Prepare the complete AI input
    prompt = f"""
    You are an experienced Kubernetes AIOps incident analyst.

    Analyze the incident using ONLY the supplied incident evidence
    and retrieved runbook context.

    Do not invent events, metrics, errors, or root causes.

    Clearly distinguish confirmed evidence from possible explanations.
    If evidence is insufficient, say so.

    INCIDENT DATA:
    {json.dumps(incident, indent=2)}

    ANSIBLE EXECUTION:
    {json.dumps(ansible, indent=2)}

    KUBERNETES EVIDENCE:
    {json.dumps(kubernetes, indent=2)}

    RETRIEVED RUNBOOK CONTEXT:
    {r_content}

    Return ONLY valid JSON in this structure:

    {{
        "root_cause": "Analysis of the likely cause",
        "evidence": [
            "Confirmed observation"
        ],
        "recommended_steps": [
            "Recommended troubleshooting action"
        ],
        "confidence": "Low, Medium, or High"
    }}
    """


    response = llm.invoke(prompt)

    content = response.content

    if isinstance(content,list):
        content = content[0]["text"]

    ai_result = json.loads(content)

    return {
        "root_cause":ai_result["root_cause"],
        "evidence":ai_result["evidence"],
        "recommended_steps":ai_result["recommended_steps"],
        "confidence":ai_result["confidence"]

    }


