#!/bin/bash
# Simula il lettore di disegni su un Raspberry Pi 4 da 1 GB, sul Mac (chip Apple M1 o successivo).
#
#   ./simula.sh                        prova di 60 s con tutte le funzioni
#   ./simula.sh --no-matrice --no-rec  togli delle funzioni (vedi README.md per l'elenco)
#   ./simula.sh --confronta            8 prove di fila, togliendo una funzione alla volta
#   ./simula.sh --limite               caso limite: carico sempre più pesante finché la RAM non finisce
#   ./simula.sh --ram 512m --cpu 0.3   cambia i limiti del finto Pi
#
# Serve Docker Desktop oppure OrbStack, aperto. La prima volta prepara il finto Pi (qualche minuto).


cd "$(dirname "$0")"

RAM="780m"      # RAM per il programma: ~900 MB visibili sul Pi 4 da 1 GB, meno ~120 MB per Raspberry Pi OS Lite
CPU="0.6"       # i 4 core del Pi 4 insieme valgono circa 0,6 core di un Mac M1
IMMAGINE="lettore-pi"
PIATTAFORMA="${SIMULA_PIATTAFORMA:-linux/arm64}"
CONFRONTA=0
LIMITE=0
ARGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --ram) RAM="$2"; shift 2 ;;
    --cpu) CPU="$2"; shift 2 ;;
    --senza-limiti) RAM=""; CPU=""; shift ;;
    --confronta) CONFRONTA=1; shift ;;
    --limite) LIMITE=1; shift ;;
    -h|--help) sed -n '2,10p' "$0"; echo; echo "Opzioni del lettore:"; sed -n '/^## Opzioni/,/^## /p' README.md; exit 0 ;;
    *) ARGS+=("$1"); shift ;;
  esac
done

rosso() { printf '\033[31m%s\033[0m\n' "$*"; }
verde() { printf '\033[32m%s\033[0m\n' "$*"; }
grigio() { printf '\033[90m%s\033[0m\n' "$*"; }

# ---- 1. Docker c'è ed è acceso?
if ! command -v docker >/dev/null 2>&1; then
  rosso "Non trovo Docker."
  echo "Installa OrbStack (https://orbstack.dev) oppure Docker Desktop (https://www.docker.com/products/docker-desktop/),"
  echo "aprilo una volta, poi rilancia ./simula.sh"
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  rosso "Docker è installato ma spento."
  echo "Apri OrbStack o Docker Desktop (deve comparire l'icona in alto, nella barra del Mac), aspetta qualche secondo e rilancia."
  exit 1
fi
if [ "$(uname -m)" != "arm64" ] && [ "$(uname -m)" != "aarch64" ]; then
  grigio "Nota: questo computer non è ARM. La simulazione va lo stesso, ma è meno fedele al Pi."
fi

# ---- 2. Preparo il finto Raspberry (solo la prima volta, poi è già pronto)
grigio "Preparo il finto Raspberry Pi (Debian 13 ARM 64 bit, come Raspberry Pi OS Lite)..."
if [ -z "${SIMULA_NO_BUILD:-}" ] && ! docker build --platform "$PIATTAFORMA" -q -t "$IMMAGINE" . >/dev/null; then
  rosso "Non sono riuscito a preparare il finto Pi. Riprova con: docker build --platform linux/arm64 -t $IMMAGINE ."
  exit 1
fi
mkdir -p risultati campioni

# ---- 3. Una prova
prova() {   # prova NOME [opzioni del lettore...]
  local nome="$1"; shift
  local out="risultati/$nome"
  rm -rf "$out"; mkdir -p "$out"
  local limiti=()
  if [ -n "$RAM" ]; then limiti+=(--memory="$RAM" --memory-swap="$RAM"); fi
  if [ -n "$CPU" ]; then
    limiti+=(--cpu-period=10000 --cpu-quota="$(awk -v c="$CPU" 'BEGIN{printf "%d", c*10000}')")
  fi
  echo
  verde "▶ Prova \"$nome\"  (RAM ${RAM:-senza limite} · CPU ${CPU:-senza limite} core)  $*"
  docker rm -f lettore-pi-prova >/dev/null 2>&1
  docker run --name lettore-pi-prova --platform "$PIATTAFORMA" "${limiti[@]}" \
    --user "$(id -u):$(id -g)" \
    -v "$PWD/prove:/opt/lettore-disegni/prove:ro" \
    -v "$PWD/campioni:/opt/lettore-disegni/campioni" \
    -v "$PWD/risultati:/opt/lettore-disegni/risultati" \
    "$IMMAGINE" --risultati "$out" --nome "$nome" "$@"
  local codice=$?
  local oom
  oom=$(docker inspect -f '{{.State.OOMKilled}}' lettore-pi-prova 2>/dev/null)
  docker rm lettore-pi-prova >/dev/null 2>&1
  if [ "$oom" = "true" ] || [ "$codice" = "137" ]; then
    rosso "✗ NON CI STA: il programma ha superato $RAM di RAM e il sistema l'ha chiuso (sul Pi succederebbe lo stesso)."
    echo "NON CI STA: superati $RAM di RAM" > "$out/esito.txt"
    return 1
  elif [ "$codice" != "0" ]; then
    rosso "✗ La prova si è fermata con un errore (codice $codice). Guarda i messaggi qui sopra."
    return 1
  fi
}

report() {   # report [--ultimo] CARTELLA_USCITA CARTELLE...
  local ult=()
  if [ "$1" = "--ultimo" ]; then ult=(--ultimo); shift; fi
  docker run --rm --platform "$PIATTAFORMA" --user "$(id -u):$(id -g)" \
    -v "$PWD/risultati:/opt/lettore-disegni/risultati" \
    --entrypoint python3 "$IMMAGINE" -m lettore.report "${ult[@]}" --uscita "$@"
}

apri() { if command -v open >/dev/null 2>&1; then open "$1"; fi; }

if [ "$LIMITE" = "1" ]; then
  # gradini sempre più pesanti, tutti con il foglio tutto pieno; mi fermo al primo che fa chiudere il programma
  P=(--durata 30 --sorgente pieno-a-pezzi)
  NOMI=()
  passo() {   # passo NOME opzioni...
    local n="$1"; shift
    prova "$n" "${P[@]}" "$@" "${ARGS[@]}"
    local ok=$?
    [ -f "risultati/$n/misure.json" ] && NOMI+=("risultati/$n")
    return $ok
  }
  passo 1-foglio-pieno-720p \
  && passo 2-cache-note-128-voci --cache-campioni --voci 128 \
  && passo 3-camera-1080p --cache-campioni --voci 128 --risoluzione 1920x1080 \
  && passo 4-camera-8MP-256-voci --cache-campioni --voci 256 --risoluzione 3280x2464 \
  && passo 5-video-in-RAM-720p --cache-campioni --voci 256 --video-ram --durata 120
  report --ultimo risultati/limite "${NOMI[@]}"
  echo; verde "Report: raspberry/risultati/limite/report.html"
  apri risultati/limite/report.html
elif [ "$CONFRONTA" = "1" ]; then
  D=(--durata 30 --secondi-per-foto 15)
  prova tutto "${D[@]}" "${ARGS[@]}"
  prova senza-matrice "${D[@]}" --no-matrice "${ARGS[@]}"
  prova senza-rec "${D[@]}" --no-rec "${ARGS[@]}"
  prova senza-anteprima "${D[@]}" --no-anteprima "${ARGS[@]}"
  prova camera-640x480 "${D[@]}" --risoluzione 640x480 "${ARGS[@]}"
  prova 5-letture-al-secondo "${D[@]}" --fps 5 "${ARGS[@]}"
  prova audio-come-prima "${D[@]}" --no-audio-processo --riserva 4 "${ARGS[@]}"
  prova minimo "${D[@]}" --no-matrice --no-rec --no-anteprima --no-led --no-chitarra-cache --risoluzione 640x480 --voci 12 "${ARGS[@]}"
  NOMI=()
  for n in tutto senza-matrice senza-rec senza-anteprima camera-640x480 5-letture-al-secondo audio-come-prima minimo; do
    [ -f "risultati/$n/misure.json" ] && NOMI+=("risultati/$n")
  done
  report risultati/confronto "${NOMI[@]}"
  echo; verde "Report: raspberry/risultati/confronto/report.html"
  apri risultati/confronto/report.html
else
  prova prova "${ARGS[@]}" || exit 1
  report risultati/prova risultati/prova
  echo
  verde "Report completo: raspberry/risultati/prova/report.html"
  grigio "Il suono è in risultati/prova/audio.wav (e la registrazione REC in registrazione-REC.wav)."
  apri risultati/prova/report.html
fi
