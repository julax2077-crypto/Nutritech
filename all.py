import RPi.GPIO as GPIO
import paho.mqtt.client as mqtt
from gpiozero import OutputDevice, PWMOutputDevice
import time
import json
import flowsensor # On importe ton fichier du capteur de débit
import buzzer
import lcdkey
import bouton

direc = 23
step_pin = 24

step = PWMOutputDevice(step_pin)
dir = OutputDevice(direc)

pas_ml = 1000 # nb de pas pour faire 1ml

# ... configuration de ton client MQTT ...
broker = "localhost"
topic_commande = "pompe/commande"

# --- MÉMOIRE DU SYSTÈME ---
pompe_en_marche = False
debit_sauvegarde = 0  # Débit si on appuie sur le bouton en premier

#### Débit inscrit sur le keypad #####
volume_cible = 0

def gerer_moteur(debit_ml_h):
    """Fait tourner le moteur à la bonne vitesse en tâche de fond sans bloquer Python."""
    global pompe_en_marche
    
    # Si on demande l'arrêt ou un débit de 0, on coupe le signal
    if not pompe_en_marche or debit_ml_h <= 0:
        step.value = 0  
        return

    # On calcule la fréquence (le nombre d'impulsions par seconde)
    pas_par_seconde = (debit_ml_h * pas_ml) / 3600
    
    dir.on()                         # marche avant
    step.frequency = pas_par_seconde # gestion de la vitesse par le raspberry pi
    step.value = 0.5                 # Signal (50% allumé, 50% éteint)

def action_bouton_physique():
    """Fonction déclenchée automatiquement quand on appuie sur le bouton."""
    global pompe_en_marche, debit_sauvegarde
    
    time.sleep(0.1)
    
    if not bouton.bouton_physique.is_pressed:
        print("Appui fantôme détecté et ignoré !")
        return
    
    if pompe_en_marche:
        # Si la pompe tourne, on l'arrête (STOP)
        print("🛑 STOP demandé via le bouton physique !")
        lcdkey.afficher_statut("POMPE: ARRETEE", "En attente")
        pompe_en_marche = False
        gerer_moteur(0)
    else:
        # Si la pompe est arrêtée, on la lance (START)
        print(f"🟢 START demandé via le bouton physique ({debit_sauvegarde} ml/h) !")
        buzzer.biper_alerte()
        lcdkey.afficher_statut("POMPE: EN ROUTE", f"Debit: {debit_sauvegarde} ml/h")
        pompe_en_marche = True
        gerer_moteur(debit_sauvegarde)

def on_message(client, userdata, msg):
    global pompe_en_marche, debit_sauvegarde # declaration de la mémoire
    try:
        donnees = json.loads(msg.payload.decode())
        statu = donnees.get("statut")
        debit = donnees.get("debit", 0)  # On récupère le débit ici
        
        if statu == "start":
            print(f"NutriTechPro --> start ({debit} mL/h)")
            debit_sauvegarde = debit  # 👉 On sauvegarde le débit reçu du web
            pompe_en_marche = True
            gerer_moteur(debit_sauvegarde)
            
            print("NutriTechPro --> start")
            buzzer.biper_alerte() # activation du buzzer au démarrage
            # Correction de lcdkey, de la fonction et de la variable debit
            lcdkey.afficher_statut("POMPE: EN ROUTE", f"Debit: {debit} ml/h")

        elif statu == "stop":
            print("NutriTechPro --> stop")
            # Correction de lcdkey et de la fonction
            lcdkey.afficher_statut("POMPE: ARRETEE", "En attente")
            gerer_moteur(0)
            pompe_en_marche = False
            
    except Exception as e:
        print("Erreur réception commande: ", e)


# Appel des fonctions de chaque composant
flowsensor.initialiser_capteur()
buzzer.initialiser_buzzer()
lcdkey.initialiser_lcdkey()
bouton.initialiser_bouton(action_bouton_physique)


client = mqtt.Client()              # 1. Création du client
client.on_message = on_message      # 2. Association de la fonction de réception
client.connect(broker, 1883, 60)    # 3. Connexion au broker local (Mosquitto)
client.subscribe(topic_commande)    # 4. Abonnement au topic des ordres (START/STOP)
client.loop_start()                 # 5. Lancement de l'écoute MQTT en tâche de fond


derniere_maj_interface = time.time()

print("Système NutriTechPro prêt et connecté au Broker MQTT...")

try:
    while True:
        # 1. GESTION DU MOTEUR (Non-bloquant)
        if pompe_en_marche and debit_sauvegarde > 0:
            time.sleep(0.1)
        else:
            time.sleep(0.01)
        
        # 👉 CORRECTIF 1 : On va chercher la touche pressée sur le clavier à chaque tour de boucle !
        touche_pressee = lcdkey.lire_touche()
        
        
        if touche_pressee == '#':
            print("⌨️ Clavier : Demande de saisie du Volume Cible...")
            # On demande une valeur en "ml"
            volume_cible = lcdkey.saisir_valeur_interactive("VOLUME CIBLE :", "ml")
            print(f"✅ Volume Cible enregistré : {volume_cible} mL")
            
            # On réaffiche l'état de la pompe
            if pompe_en_marche:
                lcdkey.afficher_statut("POMPE: EN ROUTE", f"Debit: {debit_sauvegarde} ml/h")
            else:
                lcdkey.afficher_statut("POMPE: ARRETEE", "En attente")
                
        elif touche_pressee == 'D':
            print("⌨️ Clavier : Demande de modification du Débit...")
            # On demande une valeur en "ml/h" et on l'enregistre direct dans debit_sauvegarde !
            debit_sauvegarde = lcdkey.saisir_valeur_interactive("REGLER DEBIT :", "ml/h")
            print(f"✅ Nouveau débit enregistré : {debit_sauvegarde} mL/h")
            
            # 🚀 LA MAGIE : Si la pompe tourne déjà, on change sa vitesse immédiatement !
            if pompe_en_marche:
                gerer_moteur(debit_sauvegarde)
                lcdkey.afficher_statut("POMPE: EN ROUTE", f"Debit: {debit_sauvegarde} ml/h")
            else:
                lcdkey.afficher_statut("POMPE: ARRETEE", "En attente")
                        
        # 2. ENVOI DES DONNÉES TEMPS RÉEL (Toutes les 2 secondes, sans figer le moteur)
        temps_actuel = time.time()
        if temps_actuel - derniere_maj_interface >= 2.0:
            debit_reel = flowsensor.obtenir_debit()
            
            ###### Sécurité (cap max du débit)
            if debit_reel > 4000:
                print(f"Alerteee  : Débit anormal détecté ({debit_reel} mL/h), bridé à 4000.")
                debit_reel = 4000
            elif debit_reel < 0:
                debit_reel = 0 
            
            etat = "start" if pompe_en_marche else "stop"
            
            payload = {
                "valeur": debit_reel, 
                "statut": etat,
                "volumeCible": volume_cible,
                "debitCible": debit_sauvegarde
            }
            client.publish("pompe/debit", json.dumps(payload))
            
            derniere_maj_interface = temps_actuel

except KeyboardInterrupt:
    print("Arrêt du système.")
    payload_arret = {"valeur": 0, "statut": "stop"}
    client.publish("pompe/debit", json.dumps(payload_arret), retain=True)
    client.disconnect()
    step.off()
    dir.off()