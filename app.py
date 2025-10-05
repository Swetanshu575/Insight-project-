"""
InsightCraft - Enhanced RAG Implementation with LangChain
Integrates vector store for semantic search and contextual retrieval
"""

import streamlit as st
from typing import List, Dict, Any
import os
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.vectorstores import Chroma
from langchain.schema import Document
import requests

# ==================== CONFIGURATION ====================
CEREBRAS_API_KEY = "csk-yh4mwp5dc9v8pn9vmthn9yn5w36v3myp9tt6wmvmrc6ehvfd"  # <-- PASTE YOUR API KEY HERE
CEREBRAS_MODEL = "qwen-3-coder-480b"  # <-- CONFIGURE MODEL HERE
CEREBRAS_API_URL = "https://api.cerebras.ai/v1/chat/completions"

# Vector store settings
CHROMA_PERSIST_DIR = "./chroma_db"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# ==================== LANGCHAIN RAG COMPONENTS ====================

class CerebrasLLM:
    """Custom LangChain-compatible LLM wrapper for Cerebras API"""
    
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model
        self.api_url = CEREBRAS_API_URL
    
    def generate(self, prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> str:
        """Generate response from Cerebras API"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.7,
            "top_p": 0.9
        }
        
        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            result = response.json()
            return result['choices'][0]['message']['content']
        except Exception as e:
            return f"Error: {str(e)}"

class DocumentRAGSystem:
    """RAG system for document understanding using LangChain"""
    
    def __init__(self, api_key: str, model: str):
        self.llm = CerebrasLLM(api_key, model)
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
        self.vector_store = None
        self.documents = []
    
    def process_document(self, text: str, metadata: Dict = None) -> None:
        """Process and index document for RAG"""
        # Split document into chunks
        chunks = self.text_splitter.split_text(text)
        
        # Create Document objects
        docs = [
            Document(
                page_content=chunk,
                metadata=metadata or {}
            )
            for chunk in chunks
        ]
        
        self.documents.extend(docs)
        
        # Create or update vector store
        if self.vector_store is None:
            self.vector_store = Chroma.from_documents(
                documents=docs,
                embedding=self.embeddings,
                persist_directory=CHROMA_PERSIST_DIR
            )
        else:
            self.vector_store.add_documents(docs)
        
        # Persist the vector store
        self.vector_store.persist()
    
    def semantic_search(self, query: str, k: int = 4) -> List[Document]:
        """Perform semantic search on indexed documents"""
        if self.vector_store is None:
            return []
        
        results = self.vector_store.similarity_search(query, k=k)
        return results
    
    def generate_summary(self, text: str) -> str:
        """Generate comprehensive summary"""
        system_prompt = """You are an expert document analyzer. Create structured, 
        comprehensive summaries that capture essential information."""
        
        prompt = f"""Analyze this document and provide a detailed summary.

Document:
{text[:8000]}

Provide:
1. Executive Summary (2-3 sentences)
2. Key Points (bullet points)
3. Main Themes
4. Important Details

Format clearly with headers."""
        
        return self.llm.generate(prompt, system_prompt)
    
    def extract_insights(self, text: str) -> str:
        """Extract actionable insights"""
        system_prompt = """You are an expert at identifying valuable insights, 
        patterns, and actionable information from documents."""
        
        prompt = f"""Extract key insights from this document.

Document:
{text[:8000]}

Provide:
1. Top 5 Key Insights
2. Critical Data Points
3. Actionable Recommendations
4. Notable Patterns or Trends
5. Important Quotes

Format with clear headers."""
        
        return self.llm.generate(prompt, system_prompt)
    
    def answer_question_rag(self, question: str, chat_history: List[Dict] = None) -> Dict[str, Any]:
        """Answer questions using RAG approach"""
        
        # Perform semantic search
        relevant_docs = self.semantic_search(question, k=4)
        
        # Prepare context from retrieved documents
        context = "\n\n".join([doc.page_content for doc in relevant_docs])
        
        # Prepare chat history context
        history_text = ""
        if chat_history:
            recent_history = chat_history[-3:]
            history_text = "Previous conversation:\n"
            for exchange in recent_history:
                history_text += f"Q: {exchange['question']}\nA: {exchange['answer']}\n\n"
        
        system_prompt = """You are a helpful AI assistant that answers questions 
        based on provided document context. Give accurate, detailed answers. 
        If the answer isn't in the context, say so clearly."""
        
        prompt = f"""{history_text}

Relevant Document Context:
{context}

User Question: {question}

Provide a clear, comprehensive answer based on the context above."""
        
        answer = self.llm.generate(prompt, system_prompt, max_tokens=1500)
        
        return {
            'answer': answer,
            'sources': [doc.page_content[:200] + "..." for doc in relevant_docs],
            'num_sources': len(relevant_docs)
        }
    
    def multi_query_analysis(self, queries: List[str]) -> Dict[str, str]:
        """Analyze multiple queries in batch"""
        results = {}
        for query in queries:
            result = self.answer_question_rag(query)
            results[query] = result['answer']
        return results
    
    def generate_topics(self, text: str) -> str:
        """Generate topic analysis"""
        system_prompt = """You are an expert at topic modeling and thematic analysis."""
        
        prompt = f"""Analyze this document and identify the main topics and themes.

Document:
{text[:8000]}

Provide:
1. Primary Topics (3-5 topics)
2. Secondary Themes
3. Topic Distribution (which topics are most prominent)
4. Relationships Between Topics

Format clearly."""
        
        return self.llm.generate(prompt, system_prompt)
    
    def generate_entities(self, text: str) -> str:
        """Extract named entities and key terms"""
        system_prompt = """You are an expert at entity extraction and information extraction."""
        
        prompt = f"""Extract all important entities and key terms from this document.

Document:
{text[:8000]}

Provide:
1. People mentioned
2. Organizations
3. Locations
4. Dates and Events
5. Key Technical Terms
6. Important Concepts

Format as structured lists."""
        
        return self.llm.generate(prompt, system_prompt)
    
    def compare_documents(self, text1: str, text2: str) -> str:
        """Compare two documents"""
        system_prompt = """You are an expert at comparative analysis."""
        
        prompt = f"""Compare these two documents and identify similarities and differences.

Document 1:
{text1[:4000]}

Document 2:
{text2[:4000]}

Provide:
1. Key Similarities
2. Major Differences
3. Unique Points in Each Document
4. Overall Comparison Summary

Format clearly."""
        
        return self.llm.generate(prompt, system_prompt, max_tokens=2500)
    
    def clear_vector_store(self):
        """Clear the vector store"""
        self.vector_store = None
        self.documents = []
        if os.path.exists(CHROMA_PERSIST_DIR):
            import shutil
            shutil.rmtree(CHROMA_PERSIST_DIR)

# ==================== STREAMLIT INTEGRATION ====================

@st.cache_resource
def get_rag_system():
    """Initialize and cache RAG system"""
    if not CEREBRAS_API_KEY:
        return None
    return DocumentRAGSystem(CEREBRAS_API_KEY, CEREBRAS_MODEL)

def initialize_rag_session():
    """Initialize RAG system in session state"""
    if 'rag_system' not in st.session_state:
        st.session_state.rag_system = get_rag_system()
    if 'rag_indexed' not in st.session_state:
        st.session_state.rag_indexed = False

def index_document_for_rag(doc_data: Dict):
    """Index current document for RAG"""
    if st.session_state.rag_system is None:
        return False
    
    try:
        metadata = {
            'filename': doc_data['filename'],
            'word_count': doc_data['word_count'],
            'upload_time': doc_data['upload_time']
        }
        
        st.session_state.rag_system.process_document(
            doc_data['content'],
            metadata
        )
        st.session_state.rag_indexed = True
        return True
    except Exception as e:
        st.error(f"Indexing error: {str(e)}")
        return False

def rag_answer_question(question: str, chat_history: List[Dict] = None) -> Dict:
    """Answer question using RAG"""
    if st.session_state.rag_system is None:
        return {
            'answer': "⚠️ RAG system not initialized. Please configure API key.",
            'sources': [],
            'num_sources': 0
        }
    
    if not st.session_state.rag_indexed:
        return {
            'answer': "⚠️ Document not indexed. Please wait for indexing to complete.",
            'sources': [],
            'num_sources': 0
        }
    
    return st.session_state.rag_system.answer_question_rag(question, chat_history)

# ==================== ENHANCED UI COMPONENTS ====================

def render_rag_status():
    """Display RAG system status"""
    if st.session_state.get('rag_system'):
        col1, col2 = st.columns(2)
        with col1:
            if st.session_state.get('rag_indexed'):
                st.success("🔍 RAG: Indexed & Ready")
            else:
                st.info("🔍 RAG: Awaiting Indexing")
        with col2:
            if st.session_state.rag_system.vector_store:
                num_docs = len(st.session_state.rag_system.documents)
                st.metric("Indexed Chunks", num_docs)

def render_advanced_analysis():
    """Render advanced analysis options"""
    if not st.session_state.get('current_doc'):
        return
    
    st.header("🔬 Advanced Analysis")
    
    tab1, tab2, tab3 = st.tabs(["Topic Modeling", "Entity Extraction", "Custom Queries"])
    
    with tab1:
        if st.button("📊 Analyze Topics", type="primary"):
            with st.spinner("Analyzing topics..."):
                if st.session_state.rag_system:
                    topics = st.session_state.rag_system.generate_topics(
                        st.session_state.current_doc['content']
                    )
                    st.markdown(topics)
    
    with tab2:
        if st.button("🏷️ Extract Entities", type="primary"):
            with st.spinner("Extracting entities..."):
                if st.session_state.rag_system:
                    entities = st.session_state.rag_system.generate_entities(
                        st.session_state.current_doc['content']
                    )
                    st.markdown(entities)
    
    with tab3:
        st.markdown("**Batch Query Analysis**")
        queries_text = st.text_area(
            "Enter multiple queries (one per line)",
            placeholder="What are the main findings?\nWho are the stakeholders?\nWhat are the recommendations?",
            height=150
        )
        
        if st.button("🚀 Run Batch Analysis", type="primary"):
            if queries_text:
                queries = [q.strip() for q in queries_text.split('\n') if q.strip()]
                with st.spinner(f"Analyzing {len(queries)} queries..."):
                    if st.session_state.rag_system:
                        results = st.session_state.rag_system.multi_query_analysis(queries)
                        for query, answer in results.items():
                            st.markdown(f"**Q:** {query}")
                            st.markdown(f"**A:** {answer}")
                            st.divider()

def render_enhanced_chat():
    """Enhanced chat interface with RAG"""
    if not st.session_state.get('current_doc'):
        return
    
    st.header("💬 Intelligent Q&A (RAG-Powered)")
    
    # Show indexing status
    if not st.session_state.get('rag_indexed'):
        if st.button("🔍 Index Document for Semantic Search", type="primary"):
            with st.spinner("Indexing document... This may take a moment."):
                success = index_document_for_rag(st.session_state.current_doc)
                if success:
                    st.success("✅ Document indexed successfully!")
                    st.rerun()
    else:
        st.success("✅ Document indexed - Ask questions with semantic understanding!")
    
    # Display chat history
    if st.session_state.get('chat_history'):
        st.subheader("💭 Conversation")
        for i, exchange in enumerate(st.session_state.chat_history):
            with st.container():
                st.markdown(f"**Q{i+1}:** {exchange['question']}")
                
                # Show answer
                st.markdown(f"**A{i+1}:** {exchange['answer']}")
                
                # Show sources if available
                if 'sources' in exchange and exchange['sources']:
                    with st.expander(f"📚 View {len(exchange['sources'])} Source Chunks"):
                        for j, source in enumerate(exchange['sources']):
                            st.text(f"Source {j+1}:\n{source}\n")
                
                st.divider()
    
    # Question input
    question = st.text_input(
        "Ask a question",
        placeholder="e.g., What are the key findings? What methodology was used?",
        key="enhanced_question"
    )
    
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        ask_button = st.button("🔍 Ask (RAG)", type="primary", use_container_width=True)
    with col2:
        if st.button("💾 Export Chat", use_container_width=True):
            if st.session_state.get('chat_history'):
                chat_text = "\n\n".join([
                    f"Q: {ex['question']}\nA: {ex['answer']}"
                    for ex in st.session_state.chat_history
                ])
                st.download_button(
                    "📥 Download",
                    chat_text,
                    file_name="insightcraft_chat.txt",
                    mime="text/plain"
                )
    with col3:
        if st.button("🗑️ Clear", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()
    
    if ask_button and question:
        with st.spinner("Searching and generating answer..."):
            result = rag_answer_question(question, st.session_state.chat_history)
            
            st.session_state.chat_history.append({
                'question': question,
                'answer': result['answer'],
                'sources': result.get('sources', []),
                
            })
            st.rerun()

# ==================== EXAMPLE USAGE ====================
if __name__ == "__main__":
    st.title("🧠 InsightCraft RAG System")
    st.markdown("Enhanced document intelligence with semantic search")
    
    initialize_rag_session()
    render_rag_status()
    
    # Demo text
    sample_text = st.text_area(
        "Enter sample text to test RAG",
        height=200,
        placeholder="Paste document text here..."
    )
    
    if st.button("Index Sample Text"):
        if sample_text and st.session_state.rag_system:
            doc_data = {
                'filename': 'sample.txt',
                'content': sample_text,
                'word_count': len(sample_text.split()),
                
            }
            st.session_state.current_doc = doc_data
            if index_document_for_rag(doc_data):
                st.success("Indexed!")
    
    render_enhanced_chat()
    render_advanced_analysis()
