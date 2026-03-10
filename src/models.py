from dataclasses import dataclass, field
from typing import List


@dataclass
class CandidateProfile:
    full_name: str = ""
    email: str = ""
    phone: str = ""
    years_experience: str = ""
    desired_positions: str = ""
    current_location: str = ""
    tech_stack: List[str] = field(default_factory=list)

    def missing_fields(self) -> List[str]:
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
        return len(self.missing_fields()) == 0
