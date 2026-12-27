"""Pay from work that we found."""

from fastapi import APIRouter

router = APIRouter(prefix="/pay", tags=["pay"])
