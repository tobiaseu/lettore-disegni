#!/bin/bash
# Da lanciare SUL RASPBERRY PI VERO (Raspberry Pi OS Lite 64 bit), quando arriva.
# Installa quello che serve e fa la stessa prova del Mac, ma con la camera e le casse vere.
#   ./installa-sul-pi.sh            installa e fa una prova di 60 s
#   ./installa-sul-pi.sh --no-rec   stesse opzioni di simula.sh
cd "$(dirname "$0")"
sudo apt-get update
sudo apt-get install -y --no-install-recommends python3-numpy python3-opencv python3-psutil python3-picamera2 python3-sounddevice python3-soundfile
mkdir -p risultati/pi
python3 -m lettore --sorgente camera --audio casse --risultati risultati/pi --nome raspberry-vero "$@"
python3 -m lettore.report --uscita risultati/pi risultati/pi
echo
echo "Memoria del Pi in questo momento (colonna 'used' = usata, 'available' = ancora libera):"
free -m
