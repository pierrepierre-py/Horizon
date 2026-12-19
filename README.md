# Horizon

Horizon artificiel de cockpit interactif écrit en Python avec Tkinter.

## Utilisation

```bash
python horizon.py
```

Python 3 et Tkinter sont requis. Sous Linux, installez le paquet Tkinter de votre distribution si nécessaire.

## Commandes

- **Flèche haut / bas** : modifier l'assiette en tangage.
- **Flèche gauche / droite** : modifier l'inclinaison en roulis.
- **R** : recentrer l'instrument.
- **Échap** : quitter le programme.

Maintenez une flèche enfoncée pour animer continuellement l'instrument. Le tangage est limité à ±30° et le roulis à ±60°.

## Tests

```bash
python -m unittest discover -s tests -v
```
