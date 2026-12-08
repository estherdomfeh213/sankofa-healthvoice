import json
import boto3
import os
import csv
import logging
from io import StringIO
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.client("dynamodb", region_name="us-east-1")

TABLE_NAME = os.environ.get("TABLE_NAME", "Feedback")

VALID_STATUSES = ["New", "In Progress", "Resolved", "Ignored"]


def lambda_handler(event, context):
    http_method = event.get("httpMethod", "")
    path = event.get("path", "")
    logger.info(f"Received {http_method} {path}")

    if path == "/admin/complaints" and http_method == "GET":
        return get_complaints(event)
    elif path.startswith("/admin/complaints/") and http_method == "PUT":
        return update_complaint(event)
    elif path == "/admin/export" and http_method == "GET":
        return export_complaints(event)
    else:
        return build_response(404, {"error": "Not found"})


def scan_all_items():
    """
    Paginated DynamoDB scan — handles tables larger than 1MB correctly.
    A plain scan() silently returns only the first page.
    """
    items = []
    kwargs = {"TableName": TABLE_NAME}

    while True:
        result = dynamodb.scan(**kwargs)
        items.extend(result.get("Items", []))
        last_key = result.get("LastEvaluatedKey")
        if not last_key:
            break
        kwargs["ExclusiveStartKey"] = last_key

    return items


def deserialize_item(item):
    """Convert DynamoDB attribute format to plain dict."""
    return {
        "FeedbackID":      item.get("FeedbackID",      {}).get("S", ""),
        "RawText":         item.get("RawText",          {}).get("S", ""),
        "Translation":     item.get("Translation",      {}).get("S", ""),
        "Category":        item.get("Category",         {}).get("S", "Other"),
        "Severity":        item.get("Severity",         {}).get("S", "NORMAL"),
        "Ward":            item.get("Ward",             {}).get("S", "Unknown"),
        "Status":          item.get("Status",           {}).get("S", "New"),
        "Timestamp":       item.get("Timestamp",        {}).get("S", ""),
        "InputType":       item.get("InputType",        {}).get("S", ""),
        "ResolutionNote":  item.get("ResolutionNote",   {}).get("S", ""),
        "ResolutionType":  item.get("ResolutionType",   {}).get("S", ""),
        "ResolvedBy":      item.get("ResolvedBy",       {}).get("S", ""),
    }


def get_complaints(event):
    """GET /admin/complaints — fetch all complaints with optional filters."""
    query_params = event.get("queryStringParameters") or {}
    category = query_params.get("category")
    severity = query_params.get("severity")
    status   = query_params.get("status")
    ward     = query_params.get("ward")

    try:
        items = scan_all_items()
        complaints = [deserialize_item(i) for i in items]

        # Apply filters
        if category: complaints = [c for c in complaints if c["Category"] == category]
        if severity: complaints = [c for c in complaints if c["Severity"] == severity]
        if status:   complaints = [c for c in complaints if c["Status"]   == status]
        if ward:     complaints = [c for c in complaints if c["Ward"]     == ward]

        # Newest first
        complaints.sort(key=lambda x: x["Timestamp"], reverse=True)

        logger.info(f"Returning {len(complaints)} complaints")
        return build_response(200, complaints)

    except Exception as e:
        logger.error(f"Error in get_complaints: {str(e)}", exc_info=True)
        return build_response(500, {"error": "Failed to retrieve complaints."})


def update_complaint(event):
    """PUT /admin/complaints/{id} — update complaint status with optional resolution note."""

    path_parts  = event.get("path", "").split("/")
    feedback_id = path_parts[-1] if path_parts else ""

    if not feedback_id:
        return build_response(400, {"error": "Missing complaint ID in path"})

    try:
        body       = json.loads(event.get("body") or "{}")
        new_status = body.get("status", "").strip()

        if new_status not in VALID_STATUSES:
            return build_response(400, {
                "error": f"Invalid status. Must be one of: {VALID_STATUSES}"
            })

        # Base update expression
        update_expr   = "SET #s = :s, UpdatedAt = :ts"
        expr_names    = {"#s": "Status"}
        expr_values   = {
            ":s":  {"S": new_status},
            ":ts": {"S": datetime.now(timezone.utc).isoformat()}
        }

        # Attach resolution fields if resolving
        if new_status == "Resolved":
            resolution_note = body.get("resolutionNote", "").strip()
            resolution_type = body.get("resolutionType", "").strip()
            resolved_by     = body.get("resolvedBy", "").strip()

            if resolution_note:
                update_expr += ", ResolutionNote = :rn"
                expr_values[":rn"] = {"S": resolution_note}
            if resolution_type:
                update_expr += ", ResolutionType = :rt"
                expr_values[":rt"] = {"S": resolution_type}
            if resolved_by:
                update_expr += ", ResolvedBy = :rb"
                expr_values[":rb"] = {"S": resolved_by}

        dynamodb.update_item(
            TableName=TABLE_NAME,
            Key={"FeedbackID": {"S": feedback_id}},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values
        )

        logger.info(f"Complaint {feedback_id} → {new_status}")
        return build_response(200, {
            "message":   "Complaint updated",
            "FeedbackID": feedback_id,
            "Status":    new_status
        })

    except json.JSONDecodeError:
        return build_response(400, {"error": "Invalid JSON in request body"})
    except Exception as e:
        logger.error(f"Error in update_complaint: {str(e)}", exc_info=True)
        return build_response(500, {"error": "Failed to update complaint."})


def export_complaints(event):
    """GET /admin/export — download all complaints as CSV."""
    try:
        items = scan_all_items()
        complaints = [deserialize_item(i) for i in items]
        complaints.sort(key=lambda x: x["Timestamp"], reverse=True)

        output = StringIO()
        fieldnames = ["FeedbackID", "Translation", "Category", "Severity", "Ward", "Status", "Timestamp", "ResolutionType", "ResolutionNote", "ResolvedBy"]
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(complaints)
        csv_content = output.getvalue()

        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        filename = f"sankofa_complaints_{date_str}.csv"

        logger.info(f"Exported {len(complaints)} complaints as {filename}")
        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "text/csv",
                "Content-Disposition": f"attachment; filename={filename}",
                "Access-Control-Allow-Origin": "*"
            },
            "body": csv_content
        }

    except Exception as e:
        logger.error(f"Error in export_complaints: {str(e)}", exc_info=True)
        return build_response(500, {"error": "Failed to export complaints."})


def build_response(status_code, body):
    """Standard API response with CORS headers."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,PUT,OPTIONS"
        },
        "body": json.dumps(body)
    }
