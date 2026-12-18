import os

from dotenv import load_dotenv

import json
from langchain_google_genai import ChatGoogleGenerativeAI
from AI_RAG.rag_pipeline import (load_runbook,split_documents,create_embeddings,create_vector_store,retrieve_documents)
from AI_RAG.rag_pipeline import retrieve_documents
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



def chat_with_nexus(question, history=None, dashboard_data=None):

    greetings = [
        "hi", "hello", "hey", "hii", "hiii",
        "good morning", "good afternoon", "good evening"
    ]

    normalized_question = (
        question.strip().lower().replace("!", "").replace(".", "")
    )

    if normalized_question in greetings:
        return "Hi! How can I help you today?"

    # 1. Retrieve relevant runbooks from RAG
    results = retrieve_documents(vector_store, question)

    context = "\n\n".join(
        doc.page_content for doc in results
    )

    # 2. Prepare conversation history
    conversation = ""

    if history:
        conversation = "\n".join(
            f"{item.get('role', 'user')}: {item.get('content', '')}"
            for item in history
            if isinstance(item, dict)
        )

    # 3. Prepare live infrastructure data
    infrastructure_context = json.dumps(
        dashboard_data or {
            "success": False,
            "message": "No dashboard data was supplied."
        },
        indent=2,
        default=str
    )

    # 4. Build combined Gemini prompt
    prompt = f"""
    You are YCloud AI, an intelligent DevOps and AIOps assistant.

    Your task is to analyze infrastructure using:
    1. Live dashboard information.
    2. Retrieved RAG runbooks.
    3. User questions and conversation history.

    PREVIOUS CONVERSATION:
    {conversation}

    LIVE INFRASTRUCTURE DASHBOARD DATA:
    {infrastructure_context}

    RETRIEVED RAG RUNBOOK CONTEXT:
    {context}

    USER QUESTION:
    {question}

    ANALYSIS INSTRUCTIONS:

    1. Analyze actual collected infrastructure data.
    2. Identify unhealthy Kubernetes pods and nodes.
    3. Analyze available AWS resource health.
    4. Identify open ServiceNow incidents.
    5. Correlate related infrastructure failures, logs and incidents
       only when supported by evidence.
    6. Never assume unavailable data means healthy infrastructure.
    7. Never invent metrics, incidents, logs or service status.


    IMPORTANT:

    If the user requests an overall infrastructure health report,
    analyze every available dashboard service.

    If a service collection failed, explicitly report that service
    as unavailable.

    If metrics are missing, do not invent values.

    Provide the report in this structure:

    1. Overall Infrastructure Health
    2. Kubernetes Health
    3. Observability Health
    4. AWS Health
    5. ServiceNow Incident Summary
    6. Critical Findings
    7. Potential Root Causes
    8. Recommended Actions
    9. Unavailable Data Sources

    Make the response structured, professional and easy to understand.
    OUTPUT RULES:

    1. Use clean Markdown formatting.
    2. Use short paragraphs and descriptive headings.
    3. Use tables for service status and metrics.
    4. Use bullet points for findings.
    5. Use numbered lists for recommended actions.
    6. Use status labels:
    - HEALTHY
    - DEGRADED
    - CRITICAL
    - WARNING
    - UNKNOWN
    """

    # 5. Generate AI response
    response = llm.invoke(prompt)

    content = response.content

    # 6. Normalize Gemini output
    if isinstance(content, list):
        content = "\n".join(
            item.get("text", str(item))
            if isinstance(item, dict)
            else str(item)
            for item in content
        )

    elif not isinstance(content, str):
        content = str(content)

    return content
