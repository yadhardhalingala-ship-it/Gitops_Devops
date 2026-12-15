from langgraph.graph import StateGraph,START,END
from typing import TypedDict
from AI_RAG.rag_pipeline import retrieve_documents
from AI_RAG.gemini_rag import vector_store,analyze_incident
from Servicenow.incident_updater import update_incident_AI
from Servicenow.incident_poller import Instance,username,password

class IncidentState(TypedDict):
    incident_package:dict
    retrieved_context: list
    ai_analysis: dict
    sys_id: str
    update_status:bool
    error:str


workflow=StateGraph(IncidentState)

def retrieve_context(state:IncidentState):
    print("\n[GRAPH] Retrieving runbook context...")

    incident = state["incident_package"]["incident_data"]
    query = f""""
    Kubernetes troubleshooting
    Incident type: {incident.get('incident_type')}
    Alert : {incident.get('alert_name')}
    Pod : {incident.get('pod_name')}
    Namespace : {incident.get('namespace')}
    Restart count: {incident.get('restart_count')}    
    

    """
    print("[GRAPH] Search query prepared")

    # search chromadb
    results = retrieve_documents(vector_store,query)

    context = [
        document.page_content for document in results
    ]

    print("[GRAPH] Retrieved documents:",len(context))

    return {
        "retrieved_context":context
    }



def analyze_node(state:IncidentState):
    incident_package = state["incident_package"]
    retrieved_context = state["retrieved_context"]

    #Call geminai

    analysis = analyze_incident(incident_package,retrieved_context)
    print("#2. Gemini AI Analysis completed")

    return {
        "ai_analysis":analysis
    }

def update_servicenow(state: IncidentState):
    print("\n[GRAPH] Updating existing servicenow incident \n")

    ai_analysis = state["ai_analysis"]
    sys_id = state["sys_id"]
    result = update_incident_AI(Instance,username,password,sys_id,ai_analysis)

    print("\n[GRAPH] Servicenow updated the incident successfully")

    return {
        "update_status":bool(result)
    }

workflow.add_node("retrieve_context",retrieve_context)
workflow.add_node("analyze",analyze_node)
workflow.add_node("update",update_servicenow)

#connecting nodes via edges

workflow.add_edge(START,"retrieve_context")
workflow.add_edge("retrieve_context","analyze")
workflow.add_edge("analyze","update")
workflow.add_edge("update",END)

app = workflow.compile()

def run_incident_graph(incident_package,sys_id):
    initial_state = {
        "incident_package":incident_package,
        "retrieved_context":[],
        "ai_analysis":{},
        "sys_id":sys_id,
        "update_status":False,
        "error":""
    }

    result = app.invoke(initial_state)
    return result
