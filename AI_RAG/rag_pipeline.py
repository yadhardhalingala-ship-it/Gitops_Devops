from pathlib import Path
import os
import chromadb

from dotenv import load_dotenv
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

BASE_DIR = Path(__file__).resolve().parent

RUNBOOK_PATH = BASE_DIR /"pod_restart.md"

VECTOR_DB_PATH = BASE_DIR /"vector_store"

COLLECTION_NAME = "aiops_runbooks"

load_dotenv()

def load_runbook():

    loader = TextLoader(str(RUNBOOK_PATH),encoding="utf-8")

    documents = loader.load()

    print("#1. Document Loaded")

    return documents

def split_documents(documents):
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000,chunk_overlap=150)

    chunks = splitter.split_documents(documents)

    print("#2. Documents splited into chunks ")
    return chunks

def create_embeddings():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI API KEY NOT FOUND")

    embeddings = GoogleGenerativeAIEmbeddings(model= "models/gemini-embedding-001",google_api_key=api_key)
    #Embedding means converting text into numerical vectors.

    print("#3. Chunks got converted into numerical vector called embeddings ")

    return embeddings

def create_vector_store(chunks,embeddings):
    client = chromadb.PersistentClient(path=str(VECTOR_DB_PATH))
    #PersistentClient means the database will save its data to disk.

    vector_store = Chroma(client=client,collection_name=COLLECTION_NAME,embedding_function=embeddings)
    #Why is this useful?

    #Because LangChain provides a convenient interface to ChromaDB.

    
    collection = client.get_or_create_collection(COLLECTION_NAME)

    if collection.count()==0:
        vector_store.add_documents(chunks)
        print("#4. Numerical vector list stored in vector db called chromadb")
    else:
        print("Existing vectors found:",collection.count())
        print("skipping the part of storing")
    return vector_store

def retrieve_documents(vector_store,query):
    results = vector_store.similarity_search(query,k=4)

    print("#5. Retrieve Relevant documents")

    return results

if __name__ == "__main__":

    print("\n========== AIOPS NEXUS RAG ==========\n")

    # Step 1: Load runbook
    documents = load_runbook()

    # Step 2: Split into chunks
    chunks = split_documents(documents)

    # Step 3: Initialize Gemini embeddings
    embeddings = create_embeddings()

    # Step 4: Create ChromaDB vector store
    vector_store = create_vector_store(
        chunks,
        embeddings
    )

    # Step 5: Search query
    query = (
        "What are the possible causes of Kubernetes "
        "pod restarts and how can I troubleshoot them?"
    )

    # Step 6: Retrieve relevant chunks
    results = retrieve_documents(
        vector_store,
        query
    )

    # Step 7: Display retrieved content
    print("\n========== RETRIEVED CONTEXT ==========\n")

    for index, document in enumerate(results, start=1):

        print(f"\n--- RESULT {index} ---")

        print(document.page_content)

        print("\nMetadata:", document.metadata)

    print("\n========== RAG TEST COMPLETED ==========\n")