@echo off
rem Machine qui a la carte graphique : ouvre l'interface de Subtil aux autres PC du reseau local.
rem Au premier lancement, choisir le mot de passe qu'ils devront donner. Laisser cette fenetre ouverte.
call "%~dp0Subtil.cmd" ui --reseau
