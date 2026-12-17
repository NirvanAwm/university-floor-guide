from django.db import models


class Floor(models.Model):
    number = models.PositiveIntegerField(unique=True)
    title = models.CharField(max_length=100)

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return self.title


class Section(models.Model):
    floor = models.ForeignKey(
        Floor,
        on_delete=models.CASCADE,
        related_name="sections",
    )
    code = models.CharField(max_length=20)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["floor", "code"],
                name="unique_section_per_floor",
            )
        ]

    def __str__(self):
        return f"{self.floor} - بخش {self.code}"


class Classroom(models.Model):
    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name="classrooms",
    )
    code = models.CharField(max_length=20)
    capacity = models.PositiveIntegerField(default=30)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["section", "code"],
                name="unique_classroom_per_section",
            )
        ]

    def __str__(self):
        return self.code
