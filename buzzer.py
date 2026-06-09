import threading
import time
import RPi.GPIO as GPIO


pin = 20
pwm = None

def initialiser_buzzer():
    """Initialise la broche du buzzer en mode BCM."""
    global pwm
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)  # Mode BCM obligatoire pour cohabiter avec le capteur
    GPIO.setup(pin, GPIO.OUT)
    pwm = GPIO.PWM(pin, 1)  # Fréquence initiale

def _jouer_melodie():
    """Fonction interne qui exécute la mélodie en arrière-plan."""
    alerte_sonnerie = [
        (1000, 0.15),
        (800, 0.15),
        (1000, 0.15),
        (800, 0.15),
        (0, 0.1),     # Pause
        (1200, 0.2),
        (1200, 0.2),
        (0, 0.2),
    ]
    try:
        # Répéter la sonnerie 3 fois
        for _ in range(3):
            for freq, duree in alerte_sonnerie:
                if freq == 0:
                    pwm.stop()
                else:
                    pwm.ChangeFrequency(freq)
                    pwm.start(50)
                time.sleep(duree)
            pwm.stop()
            time.sleep(0.5)  # Pause entre chaque boucle
            
    except Exception as e:
        print("Erreur lors de la lecture du buzzer :", e)

def biper_alerte():
    """Déclenche la mélodie sans bloquer le reste du programme."""
    # On lance un assistant éphémère dédié à la musique
    t = threading.Thread(target=_jouer_melodie, daemon=True)
    t.start()