"""Domain models used by the TalentScout screening workflow."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class CandidateProfile:
    """Structured candidate details collected during the screening conversation."""

    full_name: str = ""
    email: str = ""
    phone: str = ""
    years_experience: str = ""
    desired_positions: str = ""
    current_location: str = ""
    tech_stack: List[str] = field(default_factory=list)

    def missing_fields(self) -> List[str]:
        """Return field names that are still empty in the candidate profile."""
        field_map = {
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "years_experience": self.years_experience,
            "desired_positions": self.desired_positions,
            "current_location": self.current_location,
            "tech_stack": ", ".join(self.tech_stack),
        }
        return [name for name, value in field_map.items() if not str(value).strip()]

    def is_complete(self) -> bool:
        """Return whether all required profile fields have non-empty values."""
        return len(self.missing_fields()) == 0
