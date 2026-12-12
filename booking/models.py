from django.db import models


class Lab(models.Model):
    name = models.CharField(max_length=100)
    building = models.CharField(max_length=100)
    room_number = models.CharField(max_length=20)

    def __str__(self):
        return f"{self.name} ({self.building} {self.room_number})"


class Researcher(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)

    def __str__(self):
        return self.name


class Equipment(models.Model):
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('maintenance', 'Maintenance'),
        ('retired', 'Retired'),
    ]

    name = models.CharField(max_length=100)
    lab = models.ForeignKey(Lab, on_delete=models.CASCADE)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')

    def __str__(self):
        return self.name


class Booking(models.Model):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE)
    researcher = models.ForeignKey(Researcher, on_delete=models.CASCADE)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    purpose = models.TextField(blank=True)

    class Meta:
        indexes = [
            # Equality column first (equipment), range column second (start_time),
            # end_time last so the overlap check can be answered from the index alone.
            models.Index(fields=['equipment', 'start_time', 'end_time'],
                         name='booking_eq_time_idx'),
        ]

    def __str__(self):
        return f"{self.equipment.name} - {self.researcher.name} ({self.start_time})"
