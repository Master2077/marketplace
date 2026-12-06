RECENT_SELLERS_LIMIT = 10


def remember_seller(session, author_id):
    """Функция отображения недавних продавцов"""
    recent = session.get("recent_seller_ids", [])
    session["recent_seller_ids"] = [author_id] + [
        pk for pk in recent if pk != author_id
    ][:RECENT_SELLERS_LIMIT - 1]
