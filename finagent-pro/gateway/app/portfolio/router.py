"""Portfolio router — CRUD endpoints for portfolios and holdings."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import CurrentUser, DbSession
from app.portfolio.schemas import (
    HoldingCreate,
    HoldingResponse,
    PortfolioCreate,
    PortfolioDetailResponse,
    PortfolioResponse,
)
from app.portfolio.service import PortfolioService

router = APIRouter()


# ─── Portfolio CRUD ──────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=list[PortfolioResponse],
    summary="List all user portfolios",
)
async def list_portfolios(
    current_user: CurrentUser,
    db: DbSession,
):
    """Retrieve all portfolios belonging to the currently logged in user."""
    user_id = current_user.get("sub")
    return await PortfolioService.get_portfolios(user_id=user_id, db=db)


@router.post(
    "",
    response_model=PortfolioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new portfolio",
)
async def create_portfolio(
    payload: PortfolioCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    """Create a new portfolio for the authenticated user."""
    user_id = current_user.get("sub")
    return await PortfolioService.create_portfolio(user_id=user_id, name=payload.name, db=db)


@router.get(
    "/{portfolio_id}",
    response_model=PortfolioDetailResponse,
    summary="Get portfolio details and holdings",
)
async def get_portfolio(
    portfolio_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
):
    """Retrieve details of a specific portfolio, including all holdings."""
    user_id = current_user.get("sub")
    portfolio = await PortfolioService.get_portfolio(
        portfolio_id=str(portfolio_id), user_id=user_id, db=db
    )
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    holdings = await PortfolioService.get_holdings(portfolio_id=str(portfolio_id), db=db)
    portfolio["holdings"] = holdings
    return portfolio


@router.put(
    "/{portfolio_id}",
    response_model=PortfolioResponse,
    summary="Update portfolio name",
)
async def update_portfolio(
    portfolio_id: UUID,
    payload: PortfolioCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    """Update the name of an existing user portfolio."""
    user_id = current_user.get("sub")
    portfolio = await PortfolioService.update_portfolio(
        portfolio_id=str(portfolio_id), user_id=user_id, name=payload.name, db=db
    )
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found or unauthorized",
        )
    return portfolio


@router.delete(
    "/{portfolio_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a portfolio",
)
async def delete_portfolio(
    portfolio_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
):
    """Delete a portfolio and all its holdings."""
    user_id = current_user.get("sub")
    success = await PortfolioService.delete_portfolio(
        portfolio_id=str(portfolio_id), user_id=user_id, db=db
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found or unauthorized",
        )
    return


# ─── Holdings CRUD ────────────────────────────────────────────────────────────

@router.post(
    "/{portfolio_id}/holdings",
    response_model=HoldingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a holding to a portfolio",
)
async def add_holding(
    portfolio_id: UUID,
    payload: HoldingCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    """Add a new holding (stock asset) to the specified portfolio."""
    user_id = current_user.get("sub")
    # Verify portfolio ownership first
    portfolio = await PortfolioService.get_portfolio(
        portfolio_id=str(portfolio_id), user_id=user_id, db=db
    )
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    return await PortfolioService.add_holding(
        portfolio_id=str(portfolio_id),
        symbol=payload.symbol,
        quantity=payload.quantity,
        avg_cost=payload.avg_cost,
        db=db,
    )


@router.delete(
    "/{portfolio_id}/holdings/{holding_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a holding from a portfolio",
)
async def remove_holding(
    portfolio_id: UUID,
    holding_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
):
    """Remove a holding from a portfolio."""
    user_id = current_user.get("sub")
    # Verify portfolio ownership first
    portfolio = await PortfolioService.get_portfolio(
        portfolio_id=str(portfolio_id), user_id=user_id, db=db
    )
    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    success = await PortfolioService.remove_holding(
        holding_id=str(holding_id), portfolio_id=str(portfolio_id), db=db
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holding not found in this portfolio",
        )
    return
