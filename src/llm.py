from huggingface_hub import InferenceClient
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain.llms.base import LLM
from langchain.memory import ConversationBufferWindowMemory
from typing import Optional, List, Any, Dict
import os

class ConversationalHuggingFaceLLM(LLM):
    """HuggingFace LLM wrapper with conversation memory support."""
    
    client: Any = None
    conversation_history: List[Dict[str, str]] = []
    max_history_length: int = 10  # Keep last 10 exchanges
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        api_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")
        if not api_token:
            raise ValueError("HUGGINGFACEHUB_API_TOKEN environment variable is required")
        
        object.__setattr__(self, 'client', InferenceClient(
            model="mistralai/Mistral-7B-Instruct-v0.3",
            token=api_token
        ))
        object.__setattr__(self, 'conversation_history', [])

    @property
    def _llm_type(self) -> str:
        return "conversational_huggingface"
    
    def add_to_history(self, user_message: str, assistant_response: str):
        """Add a user-assistant exchange to conversation history."""
        self.conversation_history.append({
            "role": "user", 
            "content": user_message
        })
        self.conversation_history.append({
            "role": "assistant", 
            "content": assistant_response
        })
        
        # Keep only recent history to avoid context length issues
        if len(self.conversation_history) > self.max_history_length * 2:
            self.conversation_history = self.conversation_history[-(self.max_history_length * 2):]
    
    def clear_history(self):
        """Clear conversation history."""
        self.conversation_history = []
    
    def _call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs) -> str:
        try:
            # Build messages with conversation history + current prompt
            messages = []
            
            # Add conversation history
            if self.conversation_history:
                messages.extend(self.conversation_history)
            
            # Add current prompt
            messages.append({"role": "user", "content": prompt})
            
            response = self.client.chat_completion(
                messages=messages,
                max_tokens=512,
                temperature=0.2,
                stop=stop or []
            )
            
            # Extract response
            if response and hasattr(response, 'choices') and response.choices:
                assistant_response = response.choices[0].message.content
            else:
                assistant_response = str(response)
            
            return assistant_response
                
        except Exception as e:
            raise RuntimeError(f"Error calling HuggingFace API: {e}")

def setup_llm():
    """Initialize the conversational LLM."""
    return ConversationalHuggingFaceLLM()

def setup_prompt_template():
    """Create a prompt template for conversational RAG."""
    template = (
        "<|system|>\n"
        "You are a helpful and precise AI Assistant for Partido State University. "
        "Your goal is to accurately provide information from the Citizen Charter of Partido State University.\n"
        "Use the provided CONTEXT to answer the user's query. "
        "Consider the conversation history for better contextual understanding.\n"
        "If the context doesn't contain relevant information, say 'I don't have that information in the Citizen Charter.'\n"
        "CONTEXT: {context}</s>\n"
        "<|user|> {query} </s>\n"
        "<|assistant|>"
    )
    prompt = ChatPromptTemplate.from_template(template)
    output_parser = StrOutputParser()
    return prompt, output_parser

def assemble_chain(retriever, prompt, llm, output_parser):
    """Assemble the chain using retriever, prompt, LLM, and output parser."""
    return (
        {"context": retriever, "query": RunnablePassthrough()}
        | prompt
        | llm
        | output_parser
    )