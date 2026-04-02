# 🎮 RBX Market

## ✅ Fonctionnalités
- Vraie connexion OAuth Roblox (bouton officiel)
- Upload modèles .rbxm / .rbxmx
- Prix Gratuit ou Payant
- Logo personnalisé
- Design moderne et professionnel
- Base de données SQLite persistante

---

## 🔑 ÉTAPE IMPORTANTE — Créer l'app OAuth Roblox

Pour que le bouton "Continuer avec Roblox" fonctionne :

1. Va sur **create.roblox.com/credentials**
2. Clique **"Create OAuth App"**
3. Remplis :
   - **Name** : RBX Market
   - **Redirect URL** : `https://ton-site.onrender.com/auth/callback`
   - **Scopes** : `openid`, `profile`
4. Copie le **Client ID** et **Client Secret**

---

## 🚀 Déploiement Render

### Variables d'environnement (Settings → Environment)
Ajoute ces 3 variables :

| Key | Value |
|-----|-------|
| `ROBLOX_CLIENT_ID` | ton Client ID |
| `ROBLOX_CLIENT_SECRET` | ton Client Secret |
| `ROBLOX_REDIRECT_URI` | `https://ton-site.onrender.com/auth/callback` |
| `PERSISTENT_DIR` | `/data` |

### Disk persistant (Settings → Disks)
- Mount Path : `/data`
- Size : 1 GB

### Commandes
- **Build** : `pip install -r requirements.txt`
- **Start** : `.venv/bin/gunicorn app:app --bind 0.0.0.0:$PORT`

---

## 💻 Test local
```bash
pip install flask requests werkzeug gunicorn
export ROBLOX_CLIENT_ID="ton_id"
export ROBLOX_CLIENT_SECRET="ton_secret"
export ROBLOX_REDIRECT_URI="http://localhost:5000/auth/callback"
python app.py
```
