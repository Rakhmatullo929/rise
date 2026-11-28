def client_ip(request) -> str | None:
    # Caddy дописывает адрес клиента в конец X-Forwarded-For.
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[-1].strip() if forwarded else request.META.get("REMOTE_ADDR")
