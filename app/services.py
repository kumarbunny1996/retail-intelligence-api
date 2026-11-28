
from app.schemas import Priority, RetailQuery, RetailResponse


def process_retail_query(
    request: RetailQuery,
) -> RetailResponse:
    """
    Mock retail operations service.

    This implementation will later be replaced
    with an LLM-backed service.
    """

    return RetailResponse(
        status="success",
        answer=(
            "Several products require replenishment. "
            "Review current inventory levels and prioritize "
            "products below their reorder thresholds."
        ),
        priority=Priority.HIGH,
    )
