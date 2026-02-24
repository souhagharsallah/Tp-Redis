from werkzeug.security import check_password_hash

def verify_password(password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, password)

MAX_LOGINS = 10
WINDOW_SECONDS = 10 * 60  # 10 minutes

def check_login_limit(redis_client, user_identifier: str):
    key = f"login_count:{user_identifier.lower()}"

    count = redis_client.incr(key)

    if count == 1:
        redis_client.expire(key, WINDOW_SECONDS)

    if count >= MAX_LOGINS:
        return False, count

    return True, count

MAX_CALLS = 10
WINDOW_SECONDS = 10 * 60  # 10 minutes

def check_service_limit(redis_client, session_id: str, service_name: str):

    key = f"svc:{service_name}:sess:{session_id}"
    count = redis_client.incr(key)
    if count == 1:
        redis_client.expire(key, WINDOW_SECONDS)

    if count > MAX_CALLS:
        ttl = redis_client.ttl(key)
        return False, count, ttl

    ttl = redis_client.ttl(key)
    return True, count, ttl