import frappe

from helpdesk.api.knowledge_base import get_matching_articles


@frappe.whitelist(allow_guest=True)
def search_text(text: str):
    return [
        {
            "title": article.title,
            "route": f"helpdesk/kb-public/articles/{article.name}",
        }
        for article in get_matching_articles(text, ["name", "title"])
    ]
