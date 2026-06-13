"""
User roles for Role-Based Access Control (RBAC).
"""
from enum import Enum


class UserRole(str, Enum):
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"
    SUPERADMIN = "superadmin"

    @classmethod
    def hierarchy(cls) -> list["UserRole"]:
        """Return roles ordered from lowest to highest privilege."""
        return [cls.USER, cls.MODERATOR, cls.ADMIN, cls.SUPERADMIN]

    def has_privilege(self, required: "UserRole") -> bool:
        """Check if this role meets or exceeds the required role level."""
        order = self.hierarchy()
        return order.index(self) >= order.index(required)
