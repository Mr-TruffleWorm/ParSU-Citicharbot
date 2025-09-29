import os
from dotenv import load_dotenv
from src.data_processing import load_document, recursive_chunk
from src.retriever import create_embedding_model, create_vector_store, setup_retrievers
from src.llm import setup_llm, setup_prompt_template, assemble_chain
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()

class PSUChatBackend:
    def __init__(self, persist_directory="chroma_db"):
        """Initialize backend with conversation memory support."""
        self.chain = None
        self.llm = None  # Store LLM reference for conversation management
        self.persist_directory = persist_directory
        self.chunks = None
        self.vector_store = None
        self.is_initialized = False
        
        os.makedirs(self.persist_directory, exist_ok=True)

    def initialize_system(self, pdf_path="data/charter_data.pdf"):
        """Initialize the system with conversation memory."""
        try:
            logger.info("Initializing the system...")
            
            # Check token
            HF_TOKEN = os.getenv("HUGGINGFACEHUB_API_TOKEN")
            if not HF_TOKEN:
                return False, "HuggingFace API token not found."
            
            # Create embeddings and vector store
            embeddings = create_embedding_model()
            
            if not os.path.exists(pdf_path):
                return False, f"PDF file not found at {pdf_path}"

            if os.path.exists(self.persist_directory) and os.listdir(self.persist_directory):
                logger.info("Using existing vector store from %s", self.persist_directory)
                self.vector_store = create_vector_store([], embeddings, self.persist_directory)
                
                if not self.chunks:
                    logger.info("Loading document from %s", pdf_path)
                    data = load_document(pdf_path)
                    self.chunks = recursive_chunk(data)
            else:
                logger.info("Creating new vector store from document at %s", pdf_path)
                data = load_document(pdf_path)
                self.chunks = recursive_chunk(data)
                self.vector_store = create_vector_store(self.chunks, embeddings, self.persist_directory)

            # Setup retrievers
            logger.info("Setting up retrievers...")
            ensemble_retriever = setup_retrievers(self.vector_store, self.chunks)

            # Setup LLM with conversation memory
            logger.info("Setting up conversational LLM and prompt chain...")
            self.llm = setup_llm()  # Store LLM reference
            prompt, output_parser = setup_prompt_template()
            self.chain = assemble_chain(ensemble_retriever, prompt, self.llm, output_parser)
            
            self.is_initialized = True
            logger.info("System initialized successfully with conversation memory!")
            return True, "System initialized successfully with conversation memory!"
        except Exception as e:
            logger.error("Error during initialization: %s", str(e), exc_info=True)
            return False, f"Error during initialization: {str(e)}"
    
    def generate_response(self, query):
        """Generate response with conversation memory."""
        if not self.chain:
            logger.warning("Attempt to generate response with uninitialized system")
            return False, "System not initialized. Please initialize first."
        
        try:
            logger.info("Generating response for query: %s", query[:50] + "..." if len(query) > 50 else query)
            
            # Generate response
            response = self.chain.invoke(query)
            
            # Add to conversation history for context in future queries
            if self.llm and hasattr(self.llm, 'add_to_history'):
                self.llm.add_to_history(query, response)
            
            logger.info("Response generated successfully with conversation context")
            return True, response
        except Exception as e:
            logger.error("Error generating response: %s", str(e), exc_info=True)
            return False, f"Error generating response: {str(e)}"
    
    def clear_conversation_history(self):
        """Clear the conversation history."""
        if self.llm and hasattr(self.llm, 'clear_history'):
            self.llm.clear_history()
            return True, "Conversation history cleared"
        return False, "No conversation history to clear"
    
    def get_conversation_history(self):
        """Get the current conversation history."""
        if self.llm and hasattr(self.llm, 'conversation_history'):
            return self.llm.conversation_history
        return []