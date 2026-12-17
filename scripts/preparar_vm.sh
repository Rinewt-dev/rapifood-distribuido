#!/usr/bin/env bash
# Prepara una VM Ubuntu Server 24.04 para RapiFood:
#   - instala Docker + Docker Compose + git
#   - fija el nombre de la VM y la IP estática en la red Host-Only
# Uso:  sudo bash preparar_vm.sh vm1      (IP 192.168.56.10)
#       sudo bash preparar_vm.sh vm2      (IP 192.168.56.20)
set -e
if [ "$EUID" -ne 0 ]; then echo "Ejecuta con sudo: sudo bash $0 vm1|vm2"; exit 1; fi

case "$1" in
  vm1) NOMBRE=vm1-app;  IP=192.168.56.10 ;;
  vm2) NOMBRE=vm2-proc; IP=192.168.56.20 ;;
  *) echo "Uso: sudo bash $0 vm1|vm2"; exit 1 ;;
esac

echo ">> Nombre de la VM: $NOMBRE"
hostnamectl set-hostname "$NOMBRE"
sed -i "/127.0.1.1/d" /etc/hosts && echo "127.0.1.1 $NOMBRE" >> /etc/hosts

# Interfaz Host-Only = la segunda tarjeta (la primera es NAT con Internet)
IFACE=$(ls /sys/class/net | grep -E '^(enp|eth)' | sort | sed -n 2p)
if [ -z "$IFACE" ]; then
  echo "!! No encuentro la segunda tarjeta de red. Apaga la VM y en VirtualBox"
  echo "   activa Adaptador 2 = 'Adaptador solo anfitrión' (Host-Only)."; exit 1
fi
echo ">> IP $IP en la interfaz $IFACE"
cat > /etc/netplan/60-rapifood.yaml <<NET
network:
  version: 2
  ethernets:
    $IFACE:
      dhcp4: false
      addresses: [$IP/24]
NET
chmod 600 /etc/netplan/60-rapifood.yaml
# Si una VM clonada de laboratorios anteriores ya tenía IP fija en esa interfaz, se respalda ese archivo
for f in /etc/netplan/*.yaml; do
  [ "$f" = /etc/netplan/60-rapifood.yaml ] && continue
  if grep -q "192.168.56." "$f"; then echo ">> Respaldo $f (tenía otra IP 192.168.56.x)"; mv "$f" "$f.bak"; fi
done
netplan apply

if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1 || ! command -v git >/dev/null; then
  echo ">> Instalando Docker / Compose / git (tarda unos minutos)..."
  apt-get update -y
  command -v docker >/dev/null || apt-get install -y docker.io
  docker compose version >/dev/null 2>&1 || apt-get install -y docker-compose-v2 || apt-get install -y docker-compose-plugin
  apt-get install -y git curl
fi
systemctl enable --now docker
USUARIO=${SUDO_USER:-$USER}
usermod -aG docker "$USUARIO"

# Contenedores de laboratorios anteriores: se detienen para liberar puertos (5432, 5672, 8000...)
for c in $(docker ps -q); do
  n=$(docker inspect -f '{{.Name}}' "$c"); case "$n" in /rapifood-*) ;; *)
    echo ">> Deteniendo contenedor anterior $n"; docker update --restart=no "$c" >/dev/null; docker stop "$c" >/dev/null;; esac
done

echo
echo "=============================================="
echo " Listo: $NOMBRE  IP $IP"
ip -4 -br addr show "$IFACE"
docker --version; docker compose version
echo " Cierra sesión (exit) y vuelve a entrar para usar docker sin sudo."
echo "=============================================="
