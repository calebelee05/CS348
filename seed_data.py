# Run with: python manage.py shell < seed_data.py

from booking.models import Lab, Researcher, Equipment

lab1 = Lab.objects.create(name="Fluids Lab", building="ME", room_number="101")
lab2 = Lab.objects.create(name="Materials Lab", building="ME", room_number="204")

r1 = Researcher.objects.create(name="Alice Kim", email="akim@purdue.edu")
r2 = Researcher.objects.create(name="Ben Osei", email="bosei@purdue.edu")
r3 = Researcher.objects.create(name="Caleb Lee", email="lee4929@purdue.edu")

Equipment.objects.create(name="Wind Tunnel", lab=lab1, description="Small-scale subsonic tunnel", status="available")
Equipment.objects.create(name="Particle Image Velocimeter", lab=lab1, description="PIV system", status="available")
Equipment.objects.create(name="SEM", lab=lab2, description="Scanning electron microscope", status="available")
Equipment.objects.create(name="Tensile Tester", lab=lab2, description="Instron machine", status="maintenance")

print("Seed data created.")
