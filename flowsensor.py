import threading
from gpiozero import Button
from time import sleep

# Configuration du capteur
calibration = 98  #sert pour une calibration constante du YF-S402C
                 # 98 = la calibration pour 1l pour le yf-s402c 
pin = 21

# Variables globales du module
pulse_count = 0
debit_actuel_ml_h = 0

def count_pulse():
    global pulse_count
    pulse_count += 1


def _boucle_mesure():
    """Fonction qui tourne en arrière-plan pour calculer le débit chaque seconde."""
    global pulse_count, debit_actuel_ml_h
    
    flowsensor = Button(pin, pull_up=True)
    flowsensor.when_pressed = count_pulse

    while True:
        pulse_count = 0  # Réinitialise le compteur
        sleep(1)         # Attend 1 seconde pendant que les interruptions comptent
         
        # 1. Calcul du débit exact en Litres / minute (Fréquence / coefficient)
        debit_l_min = pulse_count / calibration
        
        # 2. Conversion en mL/h :
        # Pour passer de Litres à mL -> x 1000
        # Pour passer de minutes à heures -> x 60
        # 1000 x 60 = 60000
        debit_actuel_ml_h = int(debit_l_min * 60000)

def initialiser_capteur():
    """Lance la surveillance du capteur de débit en tâche de fond."""
    t = threading.Thread(target=_boucle_mesure, daemon=True)
    t.start()
    print("Capteur de débit initialisé arrière-plan.")

def obtenir_debit():
    """Permet au script principal de récupérer le dernier débit calculé."""
    return debit_actuel_ml_h