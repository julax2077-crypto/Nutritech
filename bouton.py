from gpiozero import Button

# Configuration du bouton sur le GPIO 16 avec anti-rebond de 500ms
bouton_physique = Button(16, hold_time=0.5)

def initialiser_bouton(fonction_action):
    """
    Associe la fonction à l'appui du bouton de manière automatique en arrière-plan.
    """
    bouton_physique.when_held = fonction_action
    print("Bouton physique prêt (anti-fantome).")