from typing import Literal

from pydantic import BaseModel, Field, ValidationError

ElementType = Literal["text", "table_row", "figure"]


class DocumentInfo(BaseModel):
    document_id: str
    revision: str
    equipment_id: str
    source_file: str
    access_groups: list[str]


# Révision : on prend celle de la couverture (le manuel SAN dit 1.1 sur la
# couverture mais 1.0 dans l'annexe : contradiction interne du document).
DOCUMENTS = {
    "SAN": DocumentInfo(
        document_id="SAN-MAN-001",
        revision="1.1",
        equipment_id="SAN-LAB-2000",
        source_file="Manuel_Maintenance_SAN_Projet_Integrateur.pdf",
        access_groups=["technicien", "responsable"],
    ),
    "UPS": DocumentInfo(
        document_id="UPS-MAN-001",
        revision="1.0",
        equipment_id="UPS-LAB-3000",
        source_file="Manuel_Maintenance_UPS_Projet_Integrateur.pdf",
        access_groups=["technicien", "responsable"],
    ),
}


class Element(BaseModel):
    element_id: str
    document_id: str
    revision: str
    equipment_id: str
    page: int = Field(ge=1)
    element_type: ElementType
    label: str | None = None  # FIG-02, ALARM-TAB-01, DIAG-FC-01...
    content: str
    image_file: str | None = None
    access_groups: list[str]


def make_element_id(document_id: str, page: int, kind: str, n: int) -> str:
    return f"{document_id}_p{page}_{kind}{n}"


if __name__ == "__main__":
    doc = DOCUMENTS["SAN"]
    ok = Element(
        element_id=make_element_id(doc.document_id, 5, "row", 1),
        document_id=doc.document_id,
        revision=doc.revision,
        equipment_id=doc.equipment_id,
        page=5,
        element_type="table_row",
        label="ALARM-TAB-01",
        content="Code AL-01 | Etat Orange | Chemin FC degrade | Verifier DIAG-FC-01 et FIG-02",
        access_groups=doc.access_groups,
    )
    print(ok.model_dump_json(indent=2))

    try:
        Element(**{**ok.model_dump(), "page": 0})
    except ValidationError as e:
        print("\nElement invalide refuse :", e.errors()[0]["msg"])