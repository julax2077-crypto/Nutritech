from time import sleep
from gpiozero import OutputDevice

direc = 23
step_pin = 24

step = OutputDevice(24)
dir = OutputDevice(23)

def avancer(nb_pas, sens=True, delai=0.001):
    dir.on() if sens else dir.off()
    
    for _ in range(nb_pas): 
        step.on()
        sleep(delai)
        step.off()
        sleep(delai)
        
def reculer(nb_pas, delai=0.001):
    avancer(nb_pas, sens=False, delai=delai)
    
try:
    while True:
        print("avant")
        avancer(200, sens=True)
        sleep(1)
        '''
        print("arrière")
        reculer(200, sens=False)
        sleep(1)
        '''
except KeyboardInterrupt:
    step_pin.off()
    print("arret")
