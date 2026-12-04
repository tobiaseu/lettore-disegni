# "Finto Raspberry": Debian 13 (trixie) a 64 bit ARM, la stessa base di Raspberry Pi OS Lite 64 bit.
# I pacchetti vengono da apt come sul Pi (python3-opencv, python3-numpy...), quindi pesano in RAM come sul Pi.
FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-numpy python3-opencv python3-psutil procps \
 && rm -rf /var/lib/apt/lists/*
# per leggere i campioni mp3/flac/ogg (i .wav li legge Python da solo). Riga a parte: non rifà quella sopra.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-soundfile \
 && rm -rf /var/lib/apt/lists/*

# come sul Pi: un utente normale, il programma nella sua cartella
RUN useradd -m pi && mkdir -p /opt/lettore-disegni && chmod 755 /opt/lettore-disegni
ENV HOME=/tmp
WORKDIR /opt/lettore-disegni
COPY --chmod=755 lettore ./lettore
USER pi
ENTRYPOINT ["python3", "-m", "lettore"]
