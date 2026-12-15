from backend.schemas import CompanyProfile

PRESETS: list[CompanyProfile] = [
    CompanyProfile(
        id="apex",
        company_name="Apex Mechanical & Fire Systems",
        about_summary=(
            "Southwest mechanical contractor focused on water-treatment equipment and "
            "fire-protection retrofits for federal and municipal facilities."
        ),
        primary_naics=[
            {"code": "238220", "label": "Plumbing, Heating, and Air-Conditioning Contractors"},
            {"code": "237110", "label": "Water and Sewer Line and Related Structures Construction"},
        ],
        secondary_naics=[{"code": "236220", "label": "Commercial and Institutional Building Construction"}],
        capabilities=[
            "water softener replacement",
            "water treatment systems",
            "fire hydrant systems",
            "fire sprinkler retrofit",
            "fire protection",
            "backflow prevention",
            "plumbing",
            "HVAC",
        ],
        service_regions=["CA", "NV", "AZ"],
        certifications=["small_business"],
        bonding_capacity_usd=750_000,
        max_project_value_usd=750_000,
        crew_size=18,
        key_equipment_or_licenses=["CA C-16 Fire Protection", "CA C-36 Plumbing", "NV C-1 Plumbing & Heating"],
        past_performance=[
            {"client": "Naval Air Station Fallon", "scope": "Replaced 4 commercial water softeners and brine tanks in barracks", "value_usd": 310_000, "outcome": "Completed on schedule; CPARS Satisfactory"},
            {"client": "City of Henderson, NV", "scope": "Fire hydrant replacement and valve exercising, 42 hydrants", "value_usd": 540_000, "outcome": "Completed 2 weeks early"},
            {"client": "Fort Irwin, CA", "scope": "Wet-pipe fire sprinkler retrofit, two administrative buildings", "value_usd": 465_000, "outcome": "Zero safety incidents; CPARS Very Good"},
        ],
    ),
    CompanyProfile(
        id="brightgrid",
        company_name="BrightGrid Commercial Electrical & Lighting",
        about_summary=(
            "Service-disabled veteran-owned electrical contractor delivering LED lighting "
            "retrofits and lighting controls for federal and commercial buildings."
        ),
        primary_naics=[{"code": "238210", "label": "Electrical Contractors and Other Wiring Installation Contractors"}],
        secondary_naics=[{"code": "236220", "label": "Commercial and Institutional Building Construction"}],
        capabilities=[
            "LED lighting retrofit",
            "lighting controls",
            "electrical panel upgrade",
            "exterior lighting",
            "energy efficiency",
            "electrical",
        ],
        service_regions=["NATIONWIDE"],
        certifications=["sdvosb", "small_business"],
        bonding_capacity_usd=1_500_000,
        max_project_value_usd=1_500_000,
        crew_size=32,
        key_equipment_or_licenses=["IL Electrical Contractor License", "NECA member", "Bucket trucks (6)"],
        past_performance=[
            {"client": "Edward Hines Jr. VA Hospital, IL", "scope": "LED retrofit of 3,200 interior fixtures with networked controls", "value_usd": 1_100_000, "outcome": "Cut lighting energy 58%; CPARS Exceptional"},
            {"client": "Great Lakes Naval Station, IL", "scope": "Parking lot and exterior LED pole lighting replacement", "value_usd": 620_000, "outcome": "Completed on schedule"},
        ],
    ),
]
