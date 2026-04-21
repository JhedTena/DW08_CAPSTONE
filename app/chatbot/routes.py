"""
Chatbot Routes - DeepSeek API Integration
"""
from flask import render_template, request, jsonify, current_app, session
from flask_login import current_user
from app.chatbot import bp
from app.utils.openrouter_service import OpenRouterService
from app.utils.citizen_services import get_citizen_progress
from app.utils.citizen_charter_data import (
    get_charter_matches,
    is_charter_general_intent,
    get_all_charter_links,
)
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Keywords that indicate the user wants to check their services/system progress
PROGRESS_INTENT_KEYWORDS = [
    'my progress', 'system progress', 'services progress', 'check my progress',
    'my requests', 'my applications', 'application status', 'request status',
    'services status', 'my services', 'track my', 'progress of my',
]

def _is_progress_intent(message):
    """Return True if the user message is asking for their services progress."""
    lower = (message or '').strip().lower()
    return any(kw in lower for kw in PROGRESS_INTENT_KEYWORDS)

# Cache the service instance to avoid recreating it on every request
_service_cache = None

def get_openrouter_service():
    """Get or initialize OpenRouter service with Flask config"""
    global _service_cache
    try:
        from flask import current_app
        # Prioritize OPENROUTER_API_KEY over OPENAI_API_KEY
        api_key = current_app.config.get('OPENROUTER_API_KEY') or current_app.config.get('OPENAI_API_KEY')
        
        # Logging for troubleshooting
        if not api_key:
            logger.error("=" * 60)
            logger.error("OpenRouter API key not found in config!")
            logger.error("Checking config values:")
            logger.error(f"  OPENROUTER_API_KEY: {current_app.config.get('OPENROUTER_API_KEY')}")
            logger.error(f"  OPENAI_API_KEY: {current_app.config.get('OPENAI_API_KEY')}")
            logger.error("=" * 60)
            logger.error("Make sure OPENROUTER_API_KEY is set in your .env file and restart the Flask application")
            return None
        
        # Strip whitespace in case there are spaces in the .env file
        api_key = api_key.strip()
        if not api_key:
            logger.error("OpenRouter API key is empty (may have whitespace in .env file)")
            return None
        
        # Return cached service if available
        if _service_cache is not None:
            return _service_cache
        
        model = current_app.config.get('OPENROUTER_MODEL', 'deepseek/deepseek-chat')
        service = OpenRouterService(api_key=api_key)
        if model:
            service.model = model
        
        # Cache the service
        _service_cache = service
        logger.info("=" * 60)
        logger.info("OpenRouter service initialized successfully!")
        logger.info(f"Model: {model}")
        logger.info(f"API key length: {len(api_key)} characters")
        logger.info(f"API key prefix: {api_key[:10]}...")
        logger.info("=" * 60)
        return service
    except Exception as e:
        logger.error(f"Failed to initialize OpenRouter service: {str(e)}", exc_info=True)
        _service_cache = None  # Clear cache on error
        return None

@bp.route('/', methods=['GET', 'POST'])
def chat_page():
    """Main chatbot page"""
    return render_template('chatbot/chatbot.html')

@bp.route('/api/chat/nlu', methods=['POST'])
def chat_nlu():
    """
    Chat API endpoint - Uses DeepSeek API via OpenRouter
    Matches frontend expectation: /chatbot/api/chat/nlu
    """
    try:
        data = request.get_json()
        if not data:
            logger.warning("No JSON data received in request")
            return jsonify({
                'error': 'Invalid request. Please send JSON data.',
                'status': 'error'
            }), 400
        
        user_message = data.get('message', '').strip()
        conversation_history = data.get('conversation_history', [])
        
        logger.info(f"Received message: {user_message[:50]}... (history length: {len(conversation_history)})")
        
        if not user_message:
            return jsonify({'error': 'Message is required'}), 400
        
        # Handle "check my progress" / "system progress" intent
        if _is_progress_intent(user_message):
            from app.models import Citizen
            if not current_user.is_authenticated:
                progress_response = (
                    'To check your services progress, please log in to your citizen account first. '
                    'After logging in, you can ask me again for "my progress" or "services progress", '
                    'or go to **My Services Progress** from your dashboard.'
                )
                return jsonify({
                    'response': progress_response,
                    'status': 'success',
                    'source': 'progress_intent',
                    'confidence': 1.0,
                    'timestamp': datetime.now().isoformat(),
                })
            if current_user.__class__.__name__ != 'Citizen':
                progress_response = (
                    'Services progress is available for citizen accounts. '
                    'Please log in with your citizen account to see your requests, complaints, and appointments.'
                )
                return jsonify({
                    'response': progress_response,
                    'status': 'success',
                    'source': 'progress_intent',
                    'confidence': 1.0,
                    'timestamp': datetime.now().isoformat(),
                })
            try:
                progress_data = get_citizen_progress(current_user.id)
                counts = progress_data['status_counts']
                recent = progress_data['recent_services']
                total = progress_data['total_services']
                progress_summary = (
                    f"Total services: {counts['total']} "
                    f"(Submitted: {counts['submitted']}, Under review: {counts['under_review']}, "
                    f"Accepted/Completed: {counts['accepted']}, Rejected: {counts['rejected']})."
                )
                if recent:
                    lines = [f"- {s['type']}: {s['title']} — {s['status']} ({s.get('description', '')[:50]})" for s in recent[:5]]
                    progress_summary += "\n\nRecent items:\n" + "\n".join(lines)
                else:
                    progress_summary += "\n\nYou have no submitted services or requests yet."
                # Let the AI format a friendly reply with this data
                augmented_message = (
                    f"{user_message}\n\n"
                    f"[Use the following data to answer the user's request. Summarize clearly and suggest they visit "
                    f"'My Services Progress' for full details.]\n\n"
                    f"User's services progress: {progress_summary}"
                )
                user_message = augmented_message
            except Exception as prog_err:
                logger.warning(f"Could not load progress for chatbot: {prog_err}")
                progress_response = (
                    'I could not load your services progress right now. '
                    'Please try again in a moment or go to **My Services Progress** from your dashboard.'
                )
                return jsonify({
                    'response': progress_response,
                    'status': 'success',
                    'source': 'progress_intent',
                    'confidence': 0.5,
                    'timestamp': datetime.now().isoformat(),
                })
        
        # Build Citizen Charter context from user message (display charter based on what citizen needs)
        charter_links_for_response = []
        charter_context = ""
        if is_charter_general_intent(user_message):
            all_links = get_all_charter_links()
            charter_links_for_response = all_links
            lines = [f"- {o['office_name']}: {o['charter_url']}" for o in all_links[:15]]
            charter_context = (
                "\n\n[The user is asking about the Citizen Charter. "
                "Main Citizen Charter page: /citizen-charter. "
                "Municipal offices with their own charter pages:\n" + "\n".join(lines) + "\n"
                "Tell the user they can view the full Citizen Charter at /citizen-charter and list key offices with links.]"
            )
        else:
            matches = get_charter_matches(user_message, max_matches=3)
            if matches:
                charter_links_for_response = [
                    {'office_name': m['office_name'], 'charter_url': m['charter_url'], 'services': m['services']}
                    for m in matches
                ]
                parts = []
                for m in matches:
                    services_str = ", ".join(m['services'][:5]) + ("..." if len(m['services']) > 5 else "")
                    parts.append(f"- {m['office_name']}: {m['charter_url']}. Services: {services_str}")
                charter_context = (
                    "\n\n[Relevant Citizen Charter(s) for this query (include these links in your response so the user can see requirements, fees, and processing times):\n"
                    + "\n".join(parts) + "\n]"
                )
        if charter_context:
            user_message = user_message + charter_context
        
        # Get OpenRouter service
        service = get_openrouter_service()
        if not service:
            logger.error("OpenRouter service not available - API key may be missing")
            error_message = 'I apologize, but the AI chatbot service is currently unavailable. Please contact the municipal office directly at (049) 123-4567 or visit the Municipal Hall during office hours (Monday-Friday, 8AM-5PM) for assistance.'
            return jsonify({
                'error': 'Chatbot service is not available. The AI service is not configured. Please contact the administrator.',
                'status': 'error',
                'response': error_message  # Include response so frontend can display it
            }), 503
        
        # Generate response using OpenRouter service
        try:
            result = service.generate_response(
                user_message=user_message,
                conversation_history=conversation_history,
                language="english"  # Can be detected from user message if needed
            )
            
            logger.info(f"Generated response successfully. Source: {result.get('source')}")
            
            # Return response in expected format (include charter_links when relevant for UI to display)
            payload = {
                'response': result.get('text', 'I apologize, but I could not generate a response.'),
                'status': 'success' if result.get('source') != 'error' else 'error',
                'source': result.get('source', 'unknown'),
                'confidence': result.get('confidence', 0.0),
                'timestamp': result.get('timestamp', datetime.now().isoformat())
            }
            if charter_links_for_response:
                payload['charter_links'] = charter_links_for_response
                payload['charter_main_url'] = '/citizen-charter'
            return jsonify(payload)
        except Exception as service_error:
            logger.error(f"Error in service.generate_response: {str(service_error)}", exc_info=True)
            return jsonify({
                'error': 'Error generating response. Please try again.',
                'status': 'error',
                'message': str(service_error) if current_app.debug else None
            }), 500
        
    except Exception as e:
        try:
            current_app.logger.error(f'Chatbot API error: {str(e)}', exc_info=True)
            logger.error(f'Chatbot API error: {str(e)}', exc_info=True)
        except RuntimeError:
            pass
        
        return jsonify({
            'error': 'Chatbot service temporarily unavailable. Please try again later.',
            'status': 'error',
            'message': str(e) if current_app.debug else None
        }), 500

@bp.route('/api/my-progress', methods=['GET'])
def my_progress():
    """Return current user's services progress as JSON (for citizens only)."""
    try:
        if not current_user.is_authenticated:
            return jsonify({
                'logged_in': False,
                'message': 'Please log in to view your services progress.',
            }), 200
        if current_user.__class__.__name__ != 'Citizen':
            return jsonify({
                'logged_in': True,
                'citizen': False,
                'message': 'Services progress is available for citizen accounts only.',
            }), 200
        progress_data = get_citizen_progress(current_user.id)
        return jsonify({
            'logged_in': True,
            'citizen': True,
            'status_counts': progress_data['status_counts'],
            'recent_services': progress_data['recent_services'],
            'total_services': progress_data['total_services'],
            'services_progress_url': '/citizen/services-progress',
        })
    except Exception as e:
        logger.warning(f"Error in my_progress: {e}")
        return jsonify({
            'logged_in': getattr(current_user, 'is_authenticated', False),
            'error': str(e) if current_app.debug else 'Unable to load progress.',
        }), 500

@bp.route('/api/chat/test-config', methods=['GET'])
def test_config():
    """Test endpoint to verify configuration is loaded correctly"""
    try:
        from flask import current_app
        import os
        
        # Check environment variables
        env_openrouter = os.environ.get('OPENROUTER_API_KEY')
        env_openai = os.environ.get('OPENAI_API_KEY')
        
        # Check Flask config
        config_openrouter = current_app.config.get('OPENROUTER_API_KEY')
        config_openai = current_app.config.get('OPENAI_API_KEY')
        
        return jsonify({
            'environment': {
                'OPENROUTER_API_KEY': 'SET' if env_openrouter else 'NOT SET',
                'OPENAI_API_KEY': 'SET' if env_openai else 'NOT SET',
                'openrouter_length': len(env_openrouter) if env_openrouter else 0,
            },
            'flask_config': {
                'OPENROUTER_API_KEY': 'SET' if config_openrouter else 'NOT SET',
                'OPENAI_API_KEY': 'SET' if config_openai else 'NOT SET',
                'openrouter_length': len(config_openrouter) if config_openrouter else 0,
            },
            'service_available': get_openrouter_service() is not None,
            'message': 'Check the values above to see if the API key is being loaded correctly'
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Error checking configuration'
        }), 500

@bp.route('/api/chat/status', methods=['GET'])
def chat_status():
    """Check chatbot service status"""
    try:
        from flask import current_app
        
        # Check config directly
        api_key_in_config = current_app.config.get('OPENROUTER_API_KEY')
        openai_key_in_config = current_app.config.get('OPENAI_API_KEY')
        
        service = get_openrouter_service()
        if service:
            service_info = service.get_service_info()
            return jsonify({
                'status': 'ready' if service_info.get('available') else 'unavailable',
                'message': f"Chatbot service: {service_info.get('status', 'unknown')}",
                'model': service_info.get('model', 'unknown'),
                'api_key_configured': bool(api_key_in_config or openai_key_in_config),
                'timestamp': datetime.now().isoformat()
            })
        else:
            # Provide more detailed error information
            debug_info = {}
            if current_app.debug:
                debug_info = {
                    'openrouter_key_set': bool(api_key_in_config),
                    'openai_key_set': bool(openai_key_in_config),
                    'openrouter_key_length': len(api_key_in_config) if api_key_in_config else 0,
                }
            
            return jsonify({
                'status': 'unavailable',
                'message': 'Chatbot service not initialized. OPENROUTER_API_KEY may not be set in .env file.',
                'debug': debug_info,
                'timestamp': datetime.now().isoformat()
            }), 503
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Error checking status: {str(e)}',
            'timestamp': datetime.now().isoformat()
        }), 500
