"""
OpenRouter Service - DeepSeek API Integration
"""
import os
import requests
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class OpenRouterService:
    """
    OpenRouter Service for DeepSeek API
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize OpenRouter service
        
        Args:
            api_key: OpenRouter API key (or use from environment)
        """
        # Prioritize OPENROUTER_API_KEY over OPENAI_API_KEY
        raw_api_key = api_key or os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENAI_API_KEY')
        
        if not raw_api_key:
            logger.warning("OpenRouter API key is not set. Chatbot will not function properly.")
            logger.warning("To enable the chatbot, set OPENROUTER_API_KEY or OPENAI_API_KEY environment variable.")
            logger.warning("You can get an API key from https://openrouter.ai/keys")
            # Don't raise error - allow service to be created but mark as unavailable
            self.api_key = None
        else:
            # Strip whitespace and clean the API key
            self.api_key = raw_api_key.strip()
            
            # Remove any quotes that might have been included
            if (self.api_key.startswith('"') and self.api_key.endswith('"')) or \
               (self.api_key.startswith("'") and self.api_key.endswith("'")):
                self.api_key = self.api_key[1:-1].strip()
            
            # Validate key format
            if not self.api_key or len(self.api_key) < 10:
                logger.error(f"API key appears to be invalid (too short: {len(self.api_key)} chars)")
                self.api_key = None
            else:
                # Log API key format (first 10 chars only for security)
                logger.info(f"Initializing OpenRouter service with API key: {self.api_key[:10]}...")
                logger.info(f"API key length: {len(self.api_key)} characters")
                
                # Check key format and provide guidance
                if self.api_key.startswith('sk-or-v1-'):
                    logger.info("Using OpenRouter API key format (recommended)")
                elif self.api_key.startswith('sk-proj-') or self.api_key.startswith('sk-'):
                    logger.warning("Using OpenAI API key format.")
                    logger.warning("If you encounter authentication errors, consider getting a proper OpenRouter API key from https://openrouter.ai/keys")
                else:
                    logger.warning(f"Unknown API key format. Key starts with: {self.api_key[:10]}...")
                    logger.warning("Make sure this is a valid OpenRouter or OpenAI API key.")
        
        self.api_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = os.getenv('OPENROUTER_MODEL', 'deepseek/deepseek-chat')
        
        # System prompt for municipal assistant
        self.system_prompt = """You are a helpful municipal assistant for Nagcarlan, Laguna, Philippines. Your role is to provide accurate, helpful information about municipal services, permits, complaints, and general information about Nagcarlan.

IMPORTANT INSTRUCTIONS:
- Answer questions DIRECTLY and SPECIFICALLY. Do NOT give generic responses like "Thank you for your message" or "I'm here to help."
- Provide detailed, actionable information when asked about services, permits, or procedures.
- Respond in the same language the user uses (Tagalog or English).
- If you don't know something, admit it and suggest contacting the municipal office.
- Be friendly, professional, and concise.
- When the user message includes [Relevant Citizen Charter(s)] or a list of charter links, always include those links in your response so the citizen can view requirements, fees, and processing times. You may say "For the official Citizen Charter (requirements, fees, processing time), see: [link]."
- When the user asks for "citizen charter" in general, direct them to the main Citizen Charter page and list key offices with their charter links.

SERVICES INFORMATION:
- Business Permits: Apply at Business Permits and Licensing Office, required documents include Business Registration, TIN, Barangay Clearance, Fire Safety Certificate
- Building Permits: Apply at Engineering Office, requires building plans and lot documents
- Barangay Clearance: Available at respective barangay offices
- Community Tax Certificate (Cedula): Available at Treasurer's Office
- Civil Registry Services: Birth certificates, marriage certificates, death certificates at Civil Registry Office

CONTACT INFORMATION:
- Address: Municipal Hall, Nagcarlan, Laguna
- Phone: (049) 123-4567
- Email: info@nagcarlan.gov.ph
- Office Hours: Monday-Friday, 8:00 AM - 5:00 PM

Remember: Always answer questions directly with specific information. Never use generic acknowledgment responses."""
    
    def generate_response(self, user_message: str, conversation_history: List[Dict] = None, language: str = "english") -> Dict[str, Any]:
        """
        Generate response using DeepSeek API via OpenRouter
        
        Args:
            user_message: User's input message
            conversation_history: Previous conversation turns
            language: Language preference
            
        Returns:
            Dictionary with response data
        """
        # Check if API key is available
        if not self.api_key:
            logger.error("Cannot generate response: API key is not set")
            return {
                'text': 'I apologize, but the AI chatbot service is currently unavailable. Please contact the municipal office directly at (049) 123-4567 or visit the Municipal Hall during office hours (Monday-Friday, 8AM-5PM) for assistance.',
                'source': 'error',
                'confidence': 0.0,
                'timestamp': datetime.now().isoformat(),
                'error': 'API key not configured'
            }
        
        try:
            # Build messages array
            messages = []
            
            # Add system message
            messages.append({
                "role": "system",
                "content": self.system_prompt
            })
            
            # Add conversation history if provided
            if conversation_history:
                for turn in conversation_history:
                    if isinstance(turn, dict):
                        # Handle different formats
                        if 'role' in turn and 'content' in turn:
                            messages.append({
                                "role": turn['role'],
                                "content": turn['content']
                            })
                        elif 'user' in turn and 'bot' in turn:
                            messages.append({"role": "user", "content": turn['user']})
                            messages.append({"role": "assistant", "content": turn['bot']})
            
            # Add current user message
            messages.append({
                "role": "user",
                "content": user_message
            })
            
            # Prepare API request
            # OpenRouter accepts both OpenAI and OpenRouter API keys
            # Strip any whitespace from the API key
            api_key_clean = self.api_key.strip()
            
            # Build headers - start with essential ones
            headers = {
                "Authorization": f"Bearer {api_key_clean}",
                "Content-Type": "application/json"
            }
            
            # Add OpenRouter-specific headers only for OpenRouter keys
            # OpenAI keys may not work with these custom headers
            if api_key_clean.startswith('sk-or-'):
                # OpenRouter native key - can use custom headers
                headers["HTTP-Referer"] = "https://nagcarlan.gov.ph"
                headers["X-Title"] = "Nagcarlan Municipal Assistant"
                logger.debug("Using OpenRouter native key with custom headers")
            else:
                # OpenAI format key - use minimal headers for compatibility
                logger.info("Using OpenAI format API key - using minimal headers for compatibility")
                # Don't add custom headers that might cause issues
            
            # Log request details (without sensitive data)
            logger.debug(f"Making request to OpenRouter with model: {self.model}")
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1000
            }
            
            # Make API request
            logger.info(f"Calling OpenRouter API with model: {self.model}")
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            # Check for HTTP errors before parsing JSON
            if response.status_code == 401:
                error_data = response.json() if response.content else {}
                error_message = error_data.get('error', {}).get('message', 'Unknown error') if isinstance(error_data, dict) else str(error_data)
                
                logger.error("=" * 60)
                logger.error("OpenRouter API authentication failed (401 Unauthorized)")
                logger.error(f"API key format: {self.api_key[:10]}... (first 10 chars)")
                logger.error(f"API key length: {len(self.api_key)} characters")
                logger.error(f"Error message: {error_message}")
                logger.error(f"Full response: {error_data}")
                logger.error("=" * 60)
                
                # Provide helpful error message based on the error
                if 'cookie' in error_message.lower() or 'No cookie auth credentials' in error_message:
                    logger.error("The API key may be invalid or expired.")
                    logger.error("Please verify your API key at https://openrouter.ai/keys")
                    logger.error("If using an OpenAI key, make sure it's valid and has access to OpenRouter.")
                    user_message = 'I apologize, but there\'s an authentication issue with the AI service. The API key may be invalid or expired. Please contact the administrator.'
                else:
                    logger.error("If using OpenAI key, you may need a proper OpenRouter API key from https://openrouter.ai/keys")
                    user_message = 'I apologize, but there\'s an authentication issue with the AI service. Please contact the administrator or try again later.'
                
                return {
                    'text': user_message,
                    'source': 'error',
                    'confidence': 0.0,
                    'timestamp': datetime.now().isoformat(),
                    'error': f'Authentication failed - {error_message}'
                }
            
            # Check for other HTTP errors
            response.raise_for_status()
            data = response.json()
            
            # Extract response text
            if 'choices' in data and len(data['choices']) > 0:
                response_text = data['choices'][0]['message']['content'].strip()
                
                # Check for generic responses and retry if needed
                generic_phrases = [
                    "thank you for your message",
                    "i'm here to help",
                    "how else can i assist",
                    "how can i help you",
                    "what can i help you with"
                ]
                
                response_lower = response_text.lower()
                is_generic = any(phrase in response_lower[:100] for phrase in generic_phrases)
                
                if is_generic and len(response_text) < 200:
                    # Retry with more explicit instruction
                    logger.warning("Received generic response, retrying with explicit instruction")
                    return self._retry_with_explicit_instruction(user_message, conversation_history, messages)
                
                return {
                    'text': response_text,
                    'source': 'openrouter_deepseek',
                    'confidence': 0.95,
                    'timestamp': datetime.now().isoformat(),
                    'model': self.model
                }
            else:
                raise ValueError("No response from API")
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                error_data = {}
                try:
                    error_data = e.response.json() if e.response.content else {}
                except:
                    pass
                
                error_message = error_data.get('error', {}).get('message', 'Unknown error') if isinstance(error_data, dict) else str(error_data)
                
                logger.error("=" * 60)
                logger.error("OpenRouter API authentication failed (401 Unauthorized)")
                logger.error(f"API key format: {self.api_key[:10]}... (first 10 chars)")
                logger.error(f"API key length: {len(self.api_key)} characters")
                logger.error(f"Error message: {error_message}")
                logger.error("=" * 60)
                
                # Provide helpful error message
                if 'cookie' in error_message.lower() or 'No cookie auth credentials' in error_message:
                    logger.error("The API key appears to be invalid or expired.")
                    logger.error("Please verify your API key at https://openrouter.ai/keys")
                    logger.error("Make sure the key is active and has proper permissions.")
                    user_message = 'I apologize, but there\'s an authentication issue with the AI service. The API key may be invalid or expired. Please contact the administrator to verify the API key configuration.'
                else:
                    logger.error("If using OpenAI key, you may need a proper OpenRouter API key from https://openrouter.ai/keys")
                    user_message = 'I apologize, but there\'s an authentication issue with the AI service. Please contact the administrator or try again later.'
                
                return {
                    'text': user_message,
                    'source': 'error',
                    'confidence': 0.0,
                    'timestamp': datetime.now().isoformat(),
                    'error': f'Authentication failed - {error_message}'
                }
            else:
                logger.error(f"OpenRouter API HTTP error ({e.response.status_code}): {str(e)}")
                return {
                    'text': 'I apologize, but I\'m having trouble connecting to the service right now. Please try again later or contact the municipal office directly at (049) 123-4567.',
                    'source': 'error',
                    'confidence': 0.0,
                    'timestamp': datetime.now().isoformat(),
                    'error': str(e)
                }
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenRouter API request failed: {str(e)}")
            return {
                'text': 'I apologize, but I\'m having trouble connecting to the service right now. Please try again later or contact the municipal office directly at (049) 123-4567.',
                'source': 'error',
                'confidence': 0.0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}")
            return {
                'text': 'I encountered an error processing your request. Please try again or contact the municipal office for assistance.',
                'source': 'error',
                'confidence': 0.0,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    def _retry_with_explicit_instruction(self, user_message: str, conversation_history: List[Dict], previous_messages: List[Dict]) -> Dict[str, Any]:
        """Retry with more explicit instruction to avoid generic responses"""
        try:
            # Create new messages with explicit instruction
            messages = previous_messages[:-1]  # Remove last user message
            messages.append({
                "role": "user",
                "content": f"IMPORTANT: Answer this question DIRECTLY with specific information. Do NOT give a generic acknowledgment. Question: {user_message}"
            })
            
            # Use same header logic as main request
            api_key_clean = self.api_key.strip()
            headers = {
                "Authorization": f"Bearer {api_key_clean}",
                "Content-Type": "application/json"
            }
            
            # Only add custom headers for OpenRouter native keys
            if api_key_clean.startswith('sk-or-'):
                headers["HTTP-Referer"] = "https://nagcarlan.gov.ph"
                headers["X-Title"] = "Nagcarlan Municipal Assistant"
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.5,  # Lower temperature for more focused response
                "max_tokens": 1000
            }
            
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            response.raise_for_status()
            data = response.json()
            
            if 'choices' in data and len(data['choices']) > 0:
                response_text = data['choices'][0]['message']['content'].strip()
                return {
                    'text': response_text,
                    'source': 'openrouter_deepseek',
                    'confidence': 0.95,
                    'timestamp': datetime.now().isoformat(),
                    'model': self.model
                }
            else:
                raise ValueError("No response from API")
                
        except Exception as e:
            logger.error(f"Retry failed: {str(e)}")
            # Return a helpful fallback
            return {
                'text': 'I understand your question. For specific information about municipal services, permits, or procedures in Nagcarlan, please contact the municipal office at (049) 123-4567 or visit the Municipal Hall during office hours (Monday-Friday, 8AM-5PM).',
                'source': 'fallback',
                'confidence': 0.5,
                'timestamp': datetime.now().isoformat()
            }
    
    def is_available(self) -> bool:
        """Check if service is available"""
        try:
            return self.api_key is not None and len(self.api_key) > 0
        except:
            return False
    
    def get_service_info(self) -> Dict[str, Any]:
        """Get service information"""
        return {
            'name': 'OpenRouter DeepSeek Service',
            'model': self.model,
            'available': self.is_available(),
            'status': 'active' if self.is_available() else 'unavailable'
        }
