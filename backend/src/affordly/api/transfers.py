"""Payments between own accounts that the person sorted as something else."""

from fastapi import APIRouter

router = APIRouter(prefix="/transfers", tags=["transfers"])
