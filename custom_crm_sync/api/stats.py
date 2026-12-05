import frappe
from frappe import _

ALLOWED_DOCTYPES = {"CRM Deal", "CRM Lead"}


def _accumulate_counts(
    table: str,
    dt_col: str,
    name_col: str,
    doctype: str,
    counts: dict,
    extra_sql: str = "",
    extra_params: tuple = (),
):
    if not frappe.db.exists("DocType", table):
        return
    rows = frappe.db.sql(
        f"""
        SELECT `{name_col}` AS docname, COUNT(*) AS cnt
        FROM `tab{table}`
        WHERE `{dt_col}` = %s
          AND IFNULL(`{name_col}`, '') != ''
          {extra_sql}
        GROUP BY `{name_col}`
        """,
        (doctype, *extra_params),
        as_dict=True,
    )
    for row in rows:
        name = row.docname
        if name in counts:
            counts[name] += int(row.cnt or 0)


@frappe.whitelist()
def get_activity_counts(doctype: str):
    """Return manual activity count per permitted CRM Deal or CRM Lead."""
    if doctype not in ALLOWED_DOCTYPES:
        frappe.throw(_("Invalid DocType for activity counts"), frappe.ValidationError)

    frappe.has_permission(doctype, "read", throw=True)
    permitted_names = frappe.get_list(doctype, pluck="name", limit_page_length=0)
    counts = {name: 0 for name in permitted_names}

    if not counts:
        return {"counts": counts}

    _accumulate_counts("CRM Task", "reference_doctype", "reference_docname", doctype, counts)
    _accumulate_counts("Note", "reference_doctype", "reference_docname", doctype, counts)
    _accumulate_counts("FCRM Note", "reference_doctype", "reference_docname", doctype, counts)
    _accumulate_counts("CRM Call Log", "reference_doctype", "reference_docname", doctype, counts)
    _accumulate_counts("Communication", "reference_doctype", "reference_name", doctype, counts)
    _accumulate_counts(
        "Comment",
        "reference_doctype",
        "reference_name",
        doctype,
        counts,
        extra_sql=(
            "AND comment_type = 'Comment' "
            "AND IFNULL(content, '') NOT LIKE %s "
            "AND IFNULL(content, '') NOT LIKE %s"
        ),
        extra_params=("ERPNext Quotation %", "ERPNext Sales Order %"),
    )

    return {"counts": counts}
