from dataclasses import dataclass, field

@dataclass
class Hit:
    element_id: str
    label: str | None
    page: int
    equipment_id: str
    element_type: str
    score: float
    content: str
    image_file: str | None = None
    ranks: dict[str, int] = field(default_factory=dict)

    @classmethod
    def from_point(cls, point) -> "Hit":
        p = point.payload
        return cls(
            element_id=p["element_id"],
            label=p["label"],
            page=p["page"],
            equipment_id=p["equipment_id"],
            element_type=p["element_type"],
            score=point.score,
            content=p["content"],
            image_file=p.get("image_file"),
            
        )