# Guía de despliegue — RapiFood (día de la presentación)

Tiempo estimado: 60–80 min (la mayor parte es la instalación de Ubuntu y descargas).
Estrategia: instalar **una** VM (VM1), dejarla lista con Docker y el proyecto, y **clonarla** para crear VM2.

---

## ⭐ Camino USB: importar las VMs ya armadas (≈ 20 min)

Las dos VMs se armaron y probaron en casa y se exportaron a `rapifood-vms.ova` (USB).

1. Copiar `rapifood-vms.ova` de la USB al disco de la PC (por ejemplo al Escritorio): importar directo desde la USB es más lento.
2. VirtualBox → **Archivo → Importar servicio virtualizado** → elegir el `.ova` → Siguiente.
3. Política MAC: **Incluir todas las direcciones MAC de adaptadores de red** → **Terminar**. Esperar (5–10 min).
4. Revisar la red Host-Only: **Archivo → Herramientas → Red** → debe existir una red `192.168.56.1/24`. Si no existe, **Crear**.
5. En **cada** VM: Configuración → Red → Adaptador 2 → *Adaptador sólo anfitrión* → en **Nombre** elegir la red de esa PC.
6. Iniciar **vm1-app**, esperar 1 minuto, iniciar **vm2-proc**.
7. Desde la CMD de Windows:
```
ssh richard@192.168.56.10      (VM1)   →  cd ~/rapifood-distribuido/vm1 && docker compose ps
ssh richard@192.168.56.20      (VM2)   →  cd ~/rapifood-distribuido/vm2 && docker compose ps
```
   Los contenedores arrancan solos (`restart: unless-stopped`). Si alguno no está "Up": `docker compose up -d`.
8. Abrir http://192.168.56.10 → Inicio → **Actualizar** → los 3 servicios en verde.

Si las VMs van muy lentas o aparece `soft lockup`, Windows tiene Hyper-V activo (en casa se resolvió con `bcdedit /set hypervisorlaunchtype off` como administrador + reinicio).

---

## ⚡ Camino rápido: reutilizar una VM Ubuntu 24.04 que ya está en la PC (≈ 30–40 min)

1. En la VM existente comprobar la versión: `lsb_release -d` → debe decir **Ubuntu 24.04**. Apagarla (`sudo poweroff`).
2. VirtualBox → clic derecho → **Clonar** → nombre `vm1-app`, **Generar nuevas MAC**, **Clonación completa**.
3. Repetir desde la misma VM original → nombre `vm2-proc`.
4. `vm1-app`: Sistema → 4096 MB, 2 CPU. `vm2-proc`: 3072 MB, 2 CPU.
   En ambas: Red → Adaptador 1 **NAT**, Adaptador 2 **Solo anfitrión** (192.168.56.1).
5. Arrancar `vm1-app` y ejecutar:
```bash
git clone https://github.com/Rinewt-dev/rapifood-distribuido.git
cd rapifood-distribuido
sudo bash scripts/preparar_vm.sh vm1
sudo reboot
```
6. Arrancar `vm2-proc` y hacer lo mismo con `vm2`.
7. Seguir en el **paso 6** (levantar servicios).

El script también detiene los contenedores de laboratorios anteriores y respalda una IP fija vieja si existía.

---

## Camino completo (instalar desde cero)

## 0. Antes de empezar (en Windows)

1. Descargar **Ubuntu Server 24.04 LTS** (ISO `ubuntu-24.04.x-live-server-amd64.iso`) desde ubuntu.com/download/server
   (la guía exige 24.04; no usar 26.04).
2. VirtualBox → Archivo → Herramientas → **Network Manager** → pestaña *Host-only Networks*.
   Debe existir una red con IP `192.168.56.1/24`. Si no existe, pulsar **Crear**. (Servidor DHCP: puede quedar activado.)

## 1. Crear VM1 (vm1-app)

VirtualBox → **Nueva**:

| Campo | Valor |
|---|---|
| Nombre | `vm1-app` |
| ISO | la de Ubuntu Server 24.04 |
| Omitir instalación desatendida | ✔ marcado |
| Memoria | 4096 MB |
| CPUs | 2 |
| Disco | 25 GB |

Antes de arrancar: **Configuración → Red**
- Adaptador 1: **NAT** (Internet).
- Adaptador 2: ✔ Habilitar → **Adaptador solo anfitrión** (Host-only) → la red `192.168.56.1`.

## 2. Instalar Ubuntu Server

Arrancar y aceptar los valores por defecto, salvo:
- Idioma: English (más fácil para seguir mensajes).
- Red: dejar como está (las dos tarjetas por DHCP; la IP fija se pone luego con el script).
- Perfil: nombre `richard`, servidor `vm1-app`, usuario `richard`, contraseña que recuerdes.
- **✔ Install OpenSSH server**.
- Featured snaps: no marcar nada (Docker se instala con el script).

Al terminar: *Reboot Now* (si pide, quitar la ISO: Dispositivos → Unidades ópticas → Eliminar disco) y entrar con tu usuario.

## 3. Descargar el proyecto en VM1

**Opción A — GitHub (recomendada):**
```bash
git clone https://github.com/Rinewt-dev/rapifood-distribuido.git
cd rapifood-distribuido
```

**Opción B — ZIP desde Windows** (si no hay repositorio): en Windows, en la carpeta donde está
`rapifood-distribuido.zip`, abrir CMD y ejecutar `python -m http.server 9000`. En la VM:
```bash
sudo apt-get install -y unzip
curl -O http://192.168.56.1:9000/rapifood-distribuido.zip
unzip rapifood-distribuido.zip && cd rapifood-distribuido
```
(La VM llega a Windows por la red Host-only. Si el firewall de Windows pregunta, permitir.)

## 4. Preparar VM1 (Docker + IP fija)

```bash
sudo bash scripts/preparar_vm.sh vm1
exit
```
Volver a entrar con tu usuario (para que `docker` funcione sin sudo) y comprobar:
```bash
ip -4 -br addr          # debe aparecer 192.168.56.10
docker ps               # sin error
```

## 5. Clonar VM1 → VM2 (vm2-proc)

1. Apagar VM1: `sudo poweroff`.
2. VirtualBox → clic derecho en `vm1-app` → **Clonar**:
   - Nombre: `vm2-proc`
   - Política de MAC: **Generar nuevas direcciones MAC para todos los adaptadores**
   - Tipo: **Clonación completa**
3. Configuración de `vm2-proc` → Sistema: Memoria **3072 MB**, 2 CPUs.
4. Arrancar **solo vm2-proc** primero, entrar y ejecutar:
```bash
cd rapifood-distribuido
sudo bash scripts/preparar_vm.sh vm2
sudo reboot
```
Tras reiniciar, `hostname` debe decir `vm2-proc` y `ip -4 -br addr` mostrar `192.168.56.20`.
5. Arrancar también `vm1-app`.

Comprobar conectividad (desde VM2): `ping -c 3 192.168.56.10` · (desde VM1): `ping -c 3 192.168.56.20`.

## 6. Levantar los servicios

**Primero VM1** (PostgreSQL debe estar arriba antes que MS2):
```bash
cd ~/rapifood-distribuido/vm1
docker compose up -d --build        # la 1.ª vez tarda varios minutos (descarga imágenes y compila React)
docker compose ps                   # 4 contenedores "Up" (postgres "healthy")
```

**Luego VM2:**
```bash
cd ~/rapifood-distribuido/vm2
docker compose up -d --build
docker compose ps                   # rabbitmq, ms2-reportes, worker-1, worker-2 "Up"
docker compose logs --tail 5 worker-1 worker-2   # "Conectado a RabbitMQ ... Esperando tareas en 'reportes_rapifood'"
```

## 7. Cargar datos de ejemplo (desde VM1)

```bash
cd ~/rapifood-distribuido
python3 scripts/sembrar_datos.py
```
Crea 16 productos y 150 pedidos **a través del API Gateway**.

## 8. Verificar desde Windows

| URL | Qué se ve |
|---|---|
| http://192.168.56.10 | Aplicación RapiFood (Inicio debe mostrar los 3 servicios "disponible") |
| http://192.168.56.10:8000/api/salud | JSON de salud del Gateway |
| http://192.168.56.20:15672 | Consola de RabbitMQ (usuario `rapifood`, clave `rapifood123`) |
| http://192.168.56.10:8001/docs | Swagger de MS1 |
| http://192.168.56.20:8002/docs | Swagger de MS2 |

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `permission denied ... docker.sock` | Hacer `exit` y volver a entrar (o usar `sudo docker ...`) |
| El script dice que no encuentra la segunda tarjeta | VM apagada → Configuración → Red → Adaptador 2 Host-only |
| Inicio muestra ms2-reportes "no disponible" | Levantar VM2 (`docker compose up -d` en `vm2/`) y revisar `ping 192.168.56.20` |
| ms2-reportes se reinicia | VM1 aún no está lista; esperar 30 s: reintenta solo. Ver `docker compose logs ms2-reportes` |
| Reportes quedan en PENDIENTE | `docker compose logs worker-1` en VM2; comprobar que RabbitMQ está `healthy` |
| Cambiaste algo en `.env` o código | `docker compose up -d --build` de nuevo |
| Empezar de cero (borra datos) | `docker compose down -v` y volver a `up -d --build` |
