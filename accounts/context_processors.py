from .permissions import is_admin_user


def role_flags(request):
    return {'current_user_is_admin': is_admin_user(request.user)}
