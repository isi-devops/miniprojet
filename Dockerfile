
# Image Python légère basée sur Debian
FROM python:3.12-slim

# Met à jour libzstd1 avec une version corrigée et fixée
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libzstd1=1.5.7+dfsg-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/*

# Définit le répertoire de travail
WORKDIR /app

# Crée un utilisateur non privilégié avec UID/GID fixes
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home --shell /usr/sbin/nologin appuser

# Copie le fichier Python avec les bonnes permissions
COPY --chown=10001:10001 calculator.py .

# Utilise un utilisateur non-root
USER 10001:10001

# Définit la commande de démarrage
CMD ["python", "calculator.py"]
