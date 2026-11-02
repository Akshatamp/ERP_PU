import json
import logging
from audit.models import AuditLog
from institution.models import get_current_institution

logger = logging.getLogger(__name__)


def get_client_ip(request):
    """
    Extract the client's IP address from the request.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def create_audit_log(user, action, module, description='', request=None, old_value=None, new_value=None):
    """
    Create an audit log entry.

    Args:
        user: The CustomUser instance who performed the action
        action: The action performed (e.g., 'LOGIN', 'CREATE', 'UPDATE', etc.)
        module: The module where the action was performed (e.g., 'user', 'role', etc.)
        description: Optional description of the action
        request: Optional request object to extract IP address
        old_value: Optional old value (will be converted to JSON string if dict)
        new_value: Optional new value (will be converted to JSON string if dict)

    Returns:
        AuditLog instance
    """
    ip_address = None
    if request:
        ip_address = get_client_ip(request)

    # Convert dict values to JSON strings
    if old_value and isinstance(old_value, (dict, list)):
        old_value = json.dumps(old_value)

    if new_value and isinstance(new_value, (dict, list)):
        new_value = json.dumps(new_value)

    # Use current institution from thread-local context for consistency
    # Fallback to user.institution if context is not set
    institution = get_current_institution()
    if not institution and user:
        institution = getattr(user, 'institution', None)

    try:
        audit_log = AuditLog.objects.create(
            user=user,
            institution=institution,
            action=action,
            module=module,
            description=description,
            ip_address=ip_address,
            old_value=old_value,
            new_value=new_value
        )
        return audit_log
    except Exception as e:
        # Log the error but don't raise - the calling operation should succeed
        # even if audit logging fails (e.g., during login when institution is not set)
        logger.warning(
            f"Failed to create audit log for {action} in {module}: {str(e)}. "
            f"User: {user.email if user else 'None'}, Institution: {institution}"
        )
        return None
