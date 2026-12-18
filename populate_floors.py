from buildings.models import Floor, Section, Classroom

floor, _ = Floor.objects.get_or_create(
    number=1,
    defaults={"title": "طبقه اول"}
)

sections = {
    "A": (10, 17),
    "B": (10, 19),
    "C": (10, 17),
    "D": (10, 19),
    "E": (10, 17),
}

for section_code, (start, end) in sections.items():
    section, _ = Section.objects.get_or_create(
        floor=floor,
        code=section_code
    )

    for number in range(start, end + 1):
        Classroom.objects.get_or_create(
            section=section,
            code=f"{section_code}{number}"
        )

print("44 کلاس طبقه اول بررسی و ثبت شدند.")