import threading
from time import sleep
import RPi.GPIO as GPIO
from lcd import LCD

# --- CONVERSION DES BROCHES (BOARD -> BCM) ---
ROW_PINS = [4, 17, 27, 22]
COL_PINS = [6, 13, 19, 26]

# Force l'adresse 0x27 trouvée par ton i2cdetect
lcd = LCD(i2c_addr=0x27)

keys = [
    ['1', '2', '3', 'A'],
    ['4', '5', '6', 'B'],
    ['7', '8', '9', 'C'],
    ['*', '0', '#', 'D']
]

# 👉 NOUVEAU : Mémoire tampon pour partager proprement les touches entre le Thread et le reste du code
_touche_detectee = None

def _setup_gpio():
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)  # Mode BCM requis pour la cohabitation
    for row_pin in ROW_PINS:
        GPIO.setup(row_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    for col_pin in COL_PINS:
        GPIO.setup(col_pin, GPIO.OUT)

def _read_key():
    for col_num, col_pin in enumerate(COL_PINS):
        GPIO.output(col_pin, GPIO.LOW)
        for row_num, row_pin in enumerate(ROW_PINS):
            if GPIO.input(row_pin) == GPIO.LOW:
                return keys[row_num][col_num]
        GPIO.output(col_pin, GPIO.HIGH)
    return None

# --- FONCTIONS D'AFFICHAGE PUBLIQUES ---
def afficher_statut(ligne1, ligne2=""):
    """Permet au script principal d'écrire sur l'écran LCD."""
    lcd.clear()  
    lcd.message(ligne1, 1)  
    if ligne2:
        lcd.message(ligne2, 2)

# --- BOUCLE DE SURVEILLANCE DU CLAVIER (THREAD) ---
def _boucle_clavier():
    global _touche_detectee
    _setup_gpio()
    dernier_touche = None
    
    while True:
        key = _read_key()
        if key is not None and key != dernier_touche:
            print(f"Touche détectée physiquement : {key}")
            # 👉 On sauvegarde la touche pour que all.py ou le menu interactif puisse la lire
            _touche_detectee = key
            sleep(0.3)  # Anti-rebond matériel
        dernier_touche = key
        sleep(0.05)


def lire_touche():
    """
    Permet à all.py de consommer le dernier clic de touche.
    Renvoie la touche une seule fois, puis repasse immédiatement à None.
    """
    global _touche_detectee
    touche = _touche_detectee
    _touche_detectee = None  # On vide le tampon ("consommation" de l'événement)
    return touche

def saisir_valeur_interactive(titre_ecran, unite="ml"):
    """
    Affiche un écran de saisie et attend que l'utilisateur 
    tape un nombre sur le keypad. Valide avec '*'.
    """
    afficher_statut(titre_ecran, f"Entrez: _ {unite}")
    saisie = ""
    
    while True:
        touche = lire_touche() 
        
        if touche is not None:
            # Si c'est un chiffre, on l'ajoute à la chaîne
            if touche in ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']:
                if len(saisie) < 5: 
                    saisie += touche
                    afficher_statut(titre_ecran, f"{saisie} {unite}")
            
            # Si l'utilisateur appuie sur '*', on valide
            elif touche == '*':
                if saisie == "": 
                    return 0
                return int(saisie)
                
        sleep(0.05) # Petit délai anti-rebond


def initialiser_lcdkey():
    """Lance l'écran et la détection du clavier en arrière-plan."""
    lcd.clear()
    lcd.message("NutriTechPro", 1)
    lcd.message("Demarrage...", 2)
    sleep(1)
    
    # Lance le thread de surveillance du clavier
    t = threading.Thread(target=_boucle_clavier, daemon=True)
    t.start()
    print("Interface physique (LCD + Clavier) prête.")