from flask import Flask, render_template, jsonify, request, redirect, url_for, session
import sqlite3
import os
import paho.mqtt.client as mqtt
import json
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'd7bfb80056252fceb3d1dcec07922e3f2755b4ea7e586d28d2d3a3ff16a1386d' 

chemin = "/home/juju/nutritechPro/pompe.db"

# --- MÉMOIRE GLOBALE DU SERVEUR FLASK ---
debit_actuel_pompe = 0
statut_actuel_pompe = "stop"
volume_cible_pompe = 0   
debit_cible_pompe = 0    
user_id_actuel = None

def get_db():
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row  
    return conn



########## CONFIGURATION MQTT ##########

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("CONNEXION MQTT OK")
        client.subscribe("pompe/debit")
           
def on_message(client, userdata, msg):
    global debit_actuel_pompe, statut_actuel_pompe, volume_cible_pompe, debit_cible_pompe
    topic = msg.topic
    payload = msg.payload.decode()
    
    if topic == "pompe/debit":
        try:
            donnees = json.loads(payload)
            debit_actuel_pompe = float(donnees.get("valeur", 0))
            statut_actuel_pompe = donnees.get("statut", "stop")
            volume_cible_pompe = int(donnees.get("volumeCible", 0))
            debit_cible_pompe = int(donnees.get("debitCible", 0))
        except Exception as e:
            print("Erreur:", e)
    
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.connect("127.0.0.1", 1883, 60)
mqtt_client.loop_start()


########## PAGES ET ROUTES WEB ##########

@app.route('/')
def acceuil():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db()
    try:
        requete = 'SELECT date_heure_start, date_heure_end, debit FROM log WHERE id_users = ? ORDER BY id DESC'
        lignes = conn.execute(requete, (session['user_id'],)).fetchall()
        
        logs_formates = []
        for x in lignes:
            ts_start = x["date_heure_start"]
            date_start = datetime.fromtimestamp(ts_start).strftime('%d/%m/%Y %H:%M') if ts_start else '---'
            
            ts_end = x["date_heure_end"]
            date_end = datetime.fromtimestamp(ts_end).strftime('%d/%m/%Y %H:%M') if ts_end else 'En cours / Interrompu'
            
            logs_formates.append({
                "start": date_start,
                "end": date_end,
                "debit": x["debit"]
            })
            
    except Exception as e:
        print(f"Erreur lecture historique : {e}")
        logs_formates = []
    finally:
        conn.close()
        
    return render_template("app3.html", les_logs=logs_formates)


@app.route('/debit', methods=['GET'])
def get_debit():
    global user_id_actuel
    if 'user_id' not in session:
        return jsonify({"erreur": "Non autorisé"}), 401
    
    user_id_actuel = session['user_id']
        
    return jsonify({
        "valeur": debit_actuel_pompe, 
        "statut": statut_actuel_pompe,
        "volumeCible": volume_cible_pompe,
        "debitCible": debit_cible_pompe
    })


@app.route('/publier_debit', methods=['POST'])
def publier_debit():
    if 'user_id' not in session:
        return jsonify({"erreur": "Non autorisé"}), 401

    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "message": "Pas de données reçues"}), 400

    debit = data.get('debit')
    statut = data.get('statut') 

    conn = get_db()
    try:
        if statut == "start":
            conn.execute(
                'INSERT INTO log (date_heure_start, debit, id_users) VALUES (strftime("%s", "now"), ?, ?)',
                (debit, session['user_id'])
            )
            conn.commit()
            
        elif statut == "stop":
            requete_update = '''
                UPDATE log 
                SET date_heure_end = strftime("%s", "now") 
                WHERE id = (SELECT id FROM log WHERE id_users = ? AND date_heure_end IS NULL ORDER BY id DESC LIMIT 1)
            '''
            conn.execute(requete_update, (session['user_id'],))
            conn.commit()
            
    except Exception as e:
        print(f"❌ Erreur table log : {e}")
    finally:
        conn.close()

    topic_commande = "pompe/commande"
    mqtt_client.publish(topic_commande, json.dumps(data))
    return jsonify({"status": "success"})


########## AUTHENTIFICATION ##########

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        try:
            user = conn.execute(
                'SELECT * FROM users WHERE email = ? AND password = ?',
                (email, password)).fetchone()
        finally:
            conn.close()

        if user:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            return redirect(url_for('acceuil'))
        else:
            return render_template('login.html', erreur="Email ou mot de passe incorrect")

    return render_template('login.html')
 

@app.route('/inscription', methods=['GET', 'POST'])
def inscrip():
    if request.method == 'POST':
        name = request.form['name']
        last_name = request.form['last_name']
        email = request.form['email']
        password = request.form['password']
        id_pompe = None

        conn = get_db()
        try:
            existant = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
            if existant:
                return render_template('inscription.html', erreur="Cet email est déjà utilisé")
            conn.execute('INSERT INTO users (name, last_name, email, password, id_pompe) VALUES (?, ?, ?, ?, ?)', (name, last_name, email, password, id_pompe))
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur insertion : {e}")
        finally:
            conn.close()

        return redirect(url_for('login'))
    return render_template('inscription.html')


@app.route('/deconn')
def deconn():
    session.clear()
    return redirect(url_for('login'))


@app.route('/password_reset', methods=['GET', 'POST'])
def reset():
    if request.method == 'POST':
        email = request.form['email']
        new_password = request.form['new_password']

        conn = get_db()
        try:
            user = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
            if not user:
                return render_template('reset.html', erreur="Aucun compte avec cet email")
            conn.execute('UPDATE users SET password = ? WHERE email = ?', (new_password, email))
            conn.commit()
        finally:
            conn.close()

        return redirect(url_for('login'))
    return render_template('password_reset.html')


######## BASE DE DONNÉES & PRESETS ########

@app.route('/get_presets', methods=['GET'])
def get_presets():
    if 'user_id' not in session:
        return jsonify({"erreur": "Non autorisé"}), 401
    
    conn = get_db()
    try:
        # 👉 FIX : Utilisation du vrai nom de colonne 'nom'
        lignes = conn.execute("SELECT nom, debit, volume FROM preset").fetchall()
        liste_presets = [
            {"name": x["nom"], "rate": x["debit"], "total": x["volume"]} 
            for x in lignes
        ]
        return jsonify(liste_presets)
    finally:
        conn.close()


@app.route('/save_presets', methods=['POST'])
def save_presets():
    if 'user_id' not in session:
        return jsonify({"erreur": "Non autorisé"}), 401

    data = request.get_json()
    if data is None:
        return jsonify({"status": "error", "message": "Aucune donnée reçue"}), 400

    conn = get_db()
    try:
        conn.execute("DELETE FROM preset")
        for p in data:
            # 👉 FIX : Utilisation du vrai nom de colonne 'nom' et correction de 'debit'
            conn.execute(
                "INSERT INTO preset (nom, debit, volume) VALUES (?, ?, ?)",
                (p.get('name'), p.get('rate'), p.get('total'))
            )
        conn.commit()
        return jsonify({"status": "success", "message": "Protocoles mis à jour"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        conn.close()


if __name__ == '__main__':
    app.run(debug=True, port=5000)