---
tags: [wiki, homelab, servidor/hardware]
fecha: 2026-11-22
links: [[01b Equipamiento de red]], [[04 Almacenamiento]], [[06 Monitoreo]], [[Velocidad de conexión de internet]], [[Uso de memoria RAM por VMs]], [[Topología red]]
---

# 01a Recursos para un homelab de hasta 200 usuarios

> [!info] Alcance
> Describe **recursos y requisitos, no productos**: cada componente se define por tamaño, tipo y velocidad, y se explica **por qué**. Con eso se puede elegir cualquier hardware (nuevo o usado) que cumpla. Esta nota unifica "01 Recursos" y "01 Recursos en función de usuarios estimados". Leyenda: ✅ medido · ⚠️ estimado · ❓ por medir.

## Índice de esta nota

- [[#1. Qué significa "200 usuarios"]]
- [[#2. Método - del usuario al recurso]]
  - [[#2.1 Niveles y perfiles de usuario]]
  - [[#2.2 Usuarios a peticiones y workers]]
  - [[#2.3 RAM]]
  - [[#2.4 CPU]]
  - [[#2.5 Ancho de banda]]
  - [[#2.6 Disco]]
  - [[#2.7 Base de datos]]
  - [[#2.8 Calculadora]]
  - [[#2.9 Cómo medir cada dato]]
- [[#3. Requisitos por componente]]
  - [[#3.1 Placa madre y plataforma]]
  - [[#3.2 CPU]]
  - [[#3.3 Memoria RAM]]
  - [[#3.4 Almacenamiento]]
  - [[#3.5 Red del servidor y red local]]
  - [[#3.6 Conexión a internet]]
  - [[#3.7 Energía y refrigeración]]
- [[#4. Reparto de recursos por servicio (64 GB)]]
- [[#5. Niveles de escalado]]
- [[#6. Caso real de referencia]]
- [[#7. Prueba de carga]]
- [[#8. Checklist de compra]]
- [[#9. Pendientes]]
- [[#Referencias]]

---

## 1. Qué significa "200 usuarios"

"200 usuarios" son las **personas con cuenta** en las aplicaciones del homelab. Lo que dimensiona el hardware es cuántas usan el sistema **a la vez**.

| Concepto | Valor |
|---|---|
| Usuarios registrados (objetivo máximo) | 200 |
| Simultáneos hoy | ✅ ~20 |
| Simultáneos objetivo | 50 |
| Picos | 100 |
| Tipo de carga | Webs y aplicaciones consultadas desde el navegador |

> [!info] Regla
> Se dimensiona para el **pico** (100), no para el promedio, y después se verifica con una prueba de carga ([[#7. Prueba de carga]]).

---

## 2. Método - del usuario al recurso

Convierte "cuántos usuarios" en **RAM, CPU, ancho de banda y disco**. Los valores típicos son un punto de partida ⚠️ que hay que reemplazar por mediciones propias ❓.

### 2.1 Niveles y perfiles de usuario

| Nivel | Definición | Ejemplo | Dimensiona |
|---|---|---|---|
| **Registrados** | Personas con cuenta | 200 | Disco (cuotas), base de datos |
| **Simultáneos (N)** | Con sesión abierta y navegando | 50 (pico 100) | Todo lo demás |
| **Peticiones en curso (L)** | Peticiones que el servidor procesa en este instante | ~5 | RAM de workers y CPU |

Un usuario simultáneo no consume recursos todo el tiempo: lee, piensa y después hace clic. Esa pausa es el **tiempo de reflexión (Z)** y hace que 100 usuarios generen pocas peticiones en curso.

| Perfil | Z (s entre clics) | Peticiones dinámicas por página (d) ⚠️ | Ejemplo |
|---|---|---|---|
| **Lector** | 15–30 | 1 (CMS) a 5–10 (app web) | Lee noticias o documentos |
| **Editor** | 5–10 | 3–15 | Edita, sube archivos, usa formularios |
| **Cliente de sincronización** | 30–60, **continuo** | 1–2 | App de escritorio/móvil de la nube de archivos |

> [!warning] La sincronización cuenta aparte
> Un cliente de sincronización consulta al servidor cada 30–60 s **las 24 h**, aunque el usuario no esté. 50 dispositivos son ~1–2 peticiones/s permanentes.

### 2.2 Usuarios a peticiones y workers

Ley de respuesta interactiva (ley de Little):

```text
X = N / (R + Z)      páginas por segundo
λ = X × d            peticiones dinámicas por segundo
L = λ × R            peticiones en curso (workers ocupados)
```

| Símbolo | Significa | Cómo se obtiene |
|---|---|---|
| **N** | Usuarios simultáneos | Objetivo de diseño (pico) |
| **Z** | Segundos entre clics | Tabla de perfiles o analítica |
| **R** | Tiempo de respuesta de una petición dinámica (s) | ❓ Registro del servidor web |
| **d** | Peticiones dinámicas por página | ❓ Pestaña "Red" del navegador |

⚠️ **Ejemplo (pico, solo lectores con CMS):** N = 100, Z = 10 s, R = 0,5 s, d = 1 → X = 9,5 páginas/s · λ = 9,5 pet/s · **L = 4,8 en curso**.

**Perfiles mezclados** (se suma cada perfil):

| Perfil | N | Z | R | X = N/(R+Z) |
|---|---|---|---|---|
| Lectores | 70 | 20 | 0,5 | 3,4 |
| Editores | 20 | 8 | 0,5 | 2,4 |
| Sincronización | 10 | 45 | 0,5 | 0,2 |
| **Total** | **100** | | | **6,0 páginas/s** |

> [!warning] Corrección respecto a la nota original
> La nota original calculaba el caso "Editores = 60, Lectores = 20, Sincronización = 20" como 17,89 páginas/s. Con la misma fórmula da **≈ 8,5 páginas/s** (7,06 + 0,98 + 0,44). Lo que sí crece mucho con más editores es **d** (peticiones dinámicas por página): λ = X × d, así que conviene recalcular con el d real de cada perfil.

Las peticiones **estáticas** (imágenes, CSS, JS) las sirve el servidor web o la CDN y consumen mucho menos; solo las **dinámicas** (PHP, Node, API) pasan por los workers.

**Cuántos workers configurar.** Con llegadas aleatorias (Poisson), el 99 % del tiempo las peticiones en curso no superan:

```text
workers ≈ L + 2,33 × √L
```

| L (en curso) | Workers recomendados | Margen |
|---|---|---|
| 4,8 | 10 | ×2,1 |
| 20 | 30 | ×1,5 |
| 50 | 67 | ×1,3 |

⚠️ Regla práctica: margen **×2 a ×3** en sistemas chicos, **×1,5** en grandes (cuando el servidor se carga, R sube y L también).

> [!note] Si te quedás corto
> Al agotarse los workers las peticiones hacen cola (lentitud, errores 502/504). Si además falta RAM, el sistema usa *swap* y todo se frena. Fijá el máximo de workers según la RAM disponible y no más.

### 2.3 RAM

```text
RAM de una VM = SO base + (workers × RSS por worker) + buffers de BD
              + caché de aplicación (Redis, OPcache) + reserva de caché de archivos (20–30 %)
```

| Componente ⚠️ | Típico | Depende de |
|---|---|---|
| SO base (Linux) | 0,3–0,5 GB | Servicios instalados |
| Worker PHP (WordPress) | 40–100 MB | Plugins, tamaño de página |
| Worker PHP (Nextcloud) | 80–200 MB | Apps activas, vistas previas |
| Proceso Node o Python | 50–150 MB | La aplicación |
| OPcache (PHP, compartida) | 128–256 MB | Cantidad de código |
| Buffer de base de datos | 25–50 % del tamaño de la BD (mín. 0,5–1 GB) | Conjunto de datos activo |
| Conexión a la BD | 1–10 MB c/u | Buffers por conexión |
| Redis | 128–512 MB | Caché configurado |
| nginx | 10–50 MB | Conexiones abiertas |

**Ejemplo A - VM de CMS (WordPress + BD):** 15 workers × 80 MB = 1,2 GB; + SO 0,5 + OPcache 0,25 + MariaDB 1,0 + Redis 0,25 + nginx 0,1 = **3,3 GB** → +25 % reserva ≈ 4,1 → **asignar 4–5 GB**.

**Ejemplo B - VM de nube de archivos (Nextcloud):** 20 workers × 120 MB = 2,4 GB; + SO 0,5 + OPcache 0,25 + BD 1,5 + Redis 0,5 + vistas previas 1,0 = **6,2 GB** → +25 % ≈ 7,7 → **asignar 8 GB**.

Cómo medir el RSS real **bajo carga** (no en reposo) ❓:

```bash
# Memoria proporcional real (PSS), evita contar dos veces lo compartido
smem -P php-fpm -k

# Aproximación rápida con RSS (sobreestima)
ps --no-headers -o rss -C php-fpm8.2 | awk '{s+=$1;n++} END{print s/n/1024 " MB promedio, " n " procesos"}'
```

> [!note] "Usada" no es "necesaria"
> Linux llena la RAM libre con caché de archivos. Para saber si falta memoria mirá **"disponible" (*available*)** y la actividad de *swap* ([[Uso de memoria RAM por VMs]]).

### 2.4 CPU

```text
núcleos ocupados   = λ × S              (S = segundos de CPU por petición)
núcleos necesarios = núcleos ocupados / utilización objetivo (0,6–0,7)
S = (CPU % de la VM × núcleos de la VM / 100) / peticiones por segundo
```

S **no** es R: R incluye esperas (BD, disco, red); S es solo tiempo de CPU real.

| Petición ⚠️ | S (s de CPU) |
|---|---|
| WordPress **sin** caché de página | 0,2–0,5 |
| WordPress **con** caché de página | 0,01–0,03 |
| Nextcloud (interfaz o WebDAV) | 0,1–0,4 |
| API ligera (Node, Python) | 0,01–0,1 |
| Archivo estático | < 0,001 |

Ejemplo (pico, λ = 9,5 pet/s, utilización 65 %): WordPress sin caché (S = 0,3) → 2,9 núcleos ocupados → **4,4 núcleos**; con caché (S = 0,02) → 0,19 → **0,3 núcleos**.

> [!tip] La caché de página cambia la CPU en un factor de 10 a 15
> Es la optimización con mejor relación esfuerzo/resultado antes de comprar más hardware.

Carga fija que se suma siempre ⚠️: host del hipervisor 0,5–1 · ZFS (checksum/compresión) 0,5–1 · monitoreo 0,3–0,5 · nube con sincronización 0,5–1 · **backups (ráfaga nocturna) 2–4**, que no coinciden con el pico. Los hilos (SMT) aportan ~25–30 %, no un núcleo completo: se dimensiona en **núcleos físicos**.

### 2.5 Ancho de banda

```text
Mbps web   = X × peso de página (MB) × (1 − acierto CDN) × 8
Mbps total = Mbps web + Σ (transferencias grandes simultáneas × Mbps de cada una)
```

| Dato ⚠️ | Típico | Cómo medirlo ❓ |
|---|---|---|
| Peso de página (CMS sin optimizar) | 1–3 MB | DevTools → Red |
| Peso de página optimizada | 0,3–1 MB | Ídem |
| Acierto de CDN | 60–90 % (estático) | Panel de la CDN |
| Descarga o subida grande | 20–100 Mbps c/u | Conexión del cliente |

**Ejemplo (pico):** web 9,5 × 2 MB × 0,3 × 8 = **46 Mbps** con CDN (152 sin CDN) + 5 transferencias × 50 Mbps = 250 → **≈ 300 Mbps**; con margen ×1,5 → **~450 Mbps → contratar 500 Mbps–1 Gbps simétricos**.

Lo que sale del servidor consume la **subida** del ISP: es el valor limitante. Conexiones: 100 usuarios ≈ 600 conexiones, muy por debajo de lo que soportan nginx y un router de pequeña empresa.

### 2.6 Disco

```text
IOPS = λ × (lecturas sin caché + escrituras por petición)
```

⚠️ Ejemplo: 9,5 pet/s × (1 lectura + 2 escrituras) = **~29 IOPS**.

| Disco | IOPS aprox. | ¿Alcanza para ~30 IOPS? |
|---|---|---|
| HDD 7.200 rpm | 100–200 | Justo: un backup o sincronización lo satura |
| SSD SATA | 50.000+ | Sí, con enorme margen |
| NVMe | 200.000+ | Sí, con enorme margen |

Por eso las **VMs van en SSD/NVMe**: el problema del HDD no es el promedio sino cualquier ráfaga (backup, reconstrucción, escaneo).

```text
Logs/día       = pet/s × bytes por línea × 86.400 = 9,5 × 300 B × 86.400 ≈ 250 MB/día (sin comprimir; ~10× menos comprimido)
Prometheus/día = series × (86.400 / intervalo) × ~2 B = 5.000 × (86.400/15) × 2 B ≈ 57 MB/día → ~1,7 GB por 30 días
Capacidad      = Σ (usuarios × cuota promedio) × (1 + crecimiento anual)^años × (1 / 0,8)
```

El último factor deja el sistema de archivos en **80 % de ocupación máxima**.

### 2.7 Base de datos

```text
conexiones máximas ≥ workers totales + 20 % + conexiones de administración y monitoreo
```

Cada conexión consume 1–10 MB. Más workers implica más conexiones y más RAM: el límite de workers se define **una sola vez**, mirando la RAM total.

### 2.8 Calculadora

```python
def dimensionar(N=100, Z=10, R=0.5, d=1,        # usuarios, reflexión, respuesta, pet. dinámicas por página
                S_cpu=0.3, rss_mb=100,            # CPU por petición, RAM por worker
                peso_pagina_mb=2, hit_cdn=0.7,    # peso y acierto de CDN
                descargas=5, mbps_descarga=50,    # transferencias grandes simultáneas
                io_por_peticion=3,                # operaciones de disco por petición
                margen=2.5, util=0.65):           # margen de workers y utilización objetivo de CPU
    X = N / (R + Z)
    lam = X * d
    L = lam * R
    workers = max(2, round(L * margen))
    return {
        "paginas_por_s": round(X, 1),
        "peticiones_dinamicas_por_s": round(lam, 1),
        "en_curso_L": round(L, 1),
        "workers": workers,
        "ram_workers_gb": round(workers * rss_mb / 1024, 2),
        "nucleos_cpu": round(lam * S_cpu / util, 1),
        "mbps_web": round(X * peso_pagina_mb * (1 - hit_cdn) * 8),
        "mbps_total": round(X * peso_pagina_mb * (1 - hit_cdn) * 8 + descargas * mbps_descarga),
        "iops_disco": round(lam * io_por_peticion),
    }

print(dimensionar())
# ≈ 9,5 páginas/s, 12 workers, ~1,2 GB para workers, ~4,4 núcleos, ~296 Mbps, ~29 IOPS
```

Ejecutala una vez por servicio (CMS, nube, aplicación propia) con valores medidos.

### 2.9 Cómo medir cada dato

| Dato | Herramienta | Comando o lugar |
|---|---|---|
| **R** | Log de nginx | Agregar `$request_time` al `log_format`; `awk '{s+=$NF;n++} END{print s/n}' access.log` |
| **L** | Estado de PHP-FPM | `pm.status_path` → "active processes" y "max children reached" |
| **RSS por worker** | smem | `smem -P php-fpm -k` bajo carga |
| **S** | Monitoreo + prueba de carga | Fórmula de [[#2.4 CPU]] |
| **Ancho de banda** | Monitoreo de interfaz/router | Pico de Mbps durante la prueba |
| **IOPS y latencia** | iostat | `iostat -x 5` (`r/s`, `w/s`, `await`) |
| **Acierto de CDN** | Panel de la CDN | Solicitudes en caché vs. totales |
| **Peso de página** | Navegador | DevTools → Red |

> [!note] Proceso recomendado
> 1) Calcular con valores típicos y definir hardware inicial. 2) Ejecutar la [[#7. Prueba de carga]]. 3) Medir R, RSS, S, Mbps e IOPS reales. 4) Reemplazarlos en la calculadora y ajustar. 5) Repetir al cambiar aplicaciones o usuarios.

---

## 3. Requisitos por componente

### 3.1 Placa madre y plataforma

| Recurso | Por qué se necesita | Nota para picos de 100 usuarios |
|---|---|---|
| **IPMI/BMC** | Gestión fuera de banda: encender/apagar, consola remota, montar ISOs, ver sensores sin monitor | No suma rendimiento pero reduce el MTTR. Sin IPMI: PiKVM/KVM IP + regleta inteligente |
| **ECC (RDIMM/UDIMM)** | Detecta y corrige errores de memoria; RDIMM permite más capacidad y suele ser más barato por GB usado | Verificar placa/CPU/QVL: muchas placas X99 no soportan RDIMM. No sustituye backups |
| **8–16 núcleos** | Alimentan VMs, servicios, BD, cifrado, compresión y backups. Importan IPC, frecuencia y VT-d | Suficiente si la carga está bien repartida; medir |
| **HBA dedicada (modo IT)** | Muchos discos, passthrough a TrueNAS/ZFS, SMART correcto, evita RAID "fake" | No obligatoria con 2–4 discos, muy recomendable para NAS ([[04 Almacenamiento]]) |
| **VT-d/IOMMU, ACS, SR-IOV** | Passthrough de HBA/NIC/GPU a VMs | Debe poder activarse |
| **Slots PCIe suficientes** | HBA, NIC 10 GbE, GPU y NVMe compiten por líneas | ≥ 2–3 slots además de M.2 |
| **Bifurcación PCIe** | Partir un x16 en varios x4 para NVMe | Si se prevén varios NVMe |
| **NIC Intel, dual o 10 GbE** | Mejor soporte en Linux/Proxmox que muchas Realtek; dual permite separar gestión | Intel dual como mínimo |
| **SATA/M.2/NVMe y arranque redundante** | El sistema debe arrancar aunque falle un disco | M.2 NVMe para sistema/VMs |
| **Formato, ventilación, consumo idle** | 24/7: debe caber, refrigerarse y no disparar la factura | Medir consumo en reposo |
| **BIOS actualizable y QVL** | Algunas CPU/RAM necesitan BIOS concreta | Dual BIOS si es posible |
| **PSU de calidad + UPS** | Un corte puede corromper VMs o ZFS | PSU con margen; UPS con apagado ordenado |
| **Compatibilidad Linux/Proxmox/TrueNAS** | Drivers de NIC, HBA y sensores | Verificar antes de comprar |
| **Sensores y control de ventiladores** | Ruido y temperatura bajo control | Lectura y PWM aceptables en Linux |
| **Documentación y reproducibilidad** | Una placa "modelo" debe poder replicarse | Misma revisión de placa, BIOS, CPU y RAM |

### 3.2 CPU

| Parámetro | Requisito | Por qué |
|---|---|---|
| Arquitectura | x86-64 con VT-x/AMD-V y EPT/NPT | Sin esto la virtualización es lenta o no arranca |
| IOMMU (VT-d/AMD-Vi) | Obligatorio si hay passthrough | Aislamiento seguro de dispositivos |
| Núcleos físicos | **8** (≤ 25 usuarios) · **12–16** (objetivo) | Cada VM necesita vCPU, el host 1–2, y los backups dan ráfagas de 2–4 |
| Frecuencia | **≥ 2,5 GHz sostenidos**, turbo ~3,3 GHz o más | Las peticiones web (PHP, Node) usan **un solo hilo**: la latencia depende de la frecuencia, no del número de núcleos |
| Hilos (SMT) | ~25–30 % extra | No contarlos al 100 % |
| AES-NI | Obligatorio | TLS y cifrado de discos por hardware |
| TDP | El más bajo que cumpla | 24/7: cada vatio sostenido ≈ 8,76 kWh/año |

> [!tip] Sobreasignación (*overcommit*)
> En CPU es aceptable **2:1 a 3:1** de vCPU por núcleo físico para cargas web. **En RAM no se sobreasigna.**

### 3.3 Memoria RAM

| Parámetro | Requisito | Por qué |
|---|---|---|
| Capacidad | **32 GB** (≤ 25 usuarios) · **64 GB** (objetivo) · **128 GB** (crecimiento) | Es el recurso que primero se agota. Se suma lo de cada servicio ([[#4. Reparto de recursos por servicio (64 GB)]]) y se deja 20–30 % libre |
| Tipo | **ECC** | Errores silenciosos pueden corromper archivos o BD. Pesa más con ZFS |
| Velocidad | La que soporte la plataforma | DDR4-2133 vs 3200: diferencia < 5 % en cargas web |
| Canales | Ocuparlos **todos** | Con la mitad se pierde la mitad del ancho de banda |
| Módulos | Idénticos | Mezclar fuerza la velocidad más lenta |
| Ranuras libres | Al menos la mitad | Permite crecer |
| Compatibilidad | RDIMM o UDIMM según manual; **no se mezclan** | Un módulo incompatible no arranca |

### 3.4 Almacenamiento

Se separa en tres funciones con necesidades opuestas. La configuración (RAID, ZFS, aplicaciones) está en [[04 Almacenamiento]].

**Disco de sistema y VMs - rápido y de baja latencia**

| Parámetro | Requisito | Por qué |
|---|---|---|
| Tipo | **NVMe** (SSD SATA como mínimo) | Miles de lecturas/escrituras pequeñas y aleatorias: HDD ~100–200 IOPS, SATA ~50.000+, NVMe 200.000+ |
| Capacidad | **~1 TB útil** | Discos de las VMs (~300–450 GB) + 40 % libre para snapshots y crecimiento |
| Redundancia | **2 unidades en espejo** | Si falla y no hay espejo, caen todos los servicios |
| Resistencia | **≥ 0,3 DWPD** (≈ 600 TBW por TB) | Logs, BD y snapshots; con copy-on-write la escritura real se multiplica ×3 a ×5 |
| PLP | Deseable | Evita perder escrituras sincrónicas |

**Disco de datos - capacidad y fiabilidad**

| Parámetro | Requisito | Por qué |
|---|---|---|
| Tipo | **HDD CMR** (no SMR) | SMR colapsa en reconstrucciones RAID/ZFS |
| Giro | 5.400–7.200 rpm | Más rpm = más ruido, calor y consumo |
| Capacidad útil | **≥ 2× los datos actuales** | Con espejo la útil es la mitad de la bruta; ZFS no debe superar **80 %** |
| Redundancia | **2 unidades en espejo** | Tolera un disco. **No reemplaza al backup** |
| Rendimiento | ~150–250 MB/s por unidad | Ya satura 1 GbE (~117 MB/s) |
| Clase | Pensados para NAS (24/7) | Vibración y garantía |

**Destino de backups - independiente**

| Parámetro | Requisito | Por qué |
|---|---|---|
| Capacidad | **≥ 500 GB** | Varias versiones y deduplicación |
| Ubicación | **Otro disco físico, mejor otro equipo o sitio** | Un backup en el mismo disco que el dato no es un backup |

> [!warning] Tiempo de copia
> 1 TB a 117 MB/s (1 GbE) ≈ 2,4 h; a ~290 MB/s (2,5 GbE) ≈ 1 h. Ese tiempo define la ventana de backup (fuera del horario pico).

### 3.5 Red del servidor y red local

El detalle de equipos (router, switch, APs, cableado) está en [[01b Equipamiento de red]].

| Parámetro | Requisito | Por qué |
|---|---|---|
| Puertos del servidor | **2 × Ethernet ≥ 1 GbE** (ideal 2,5 GbE) | 1 GbE ≈ 940 Mbps útiles; 2,5 GbE ayuda en copias internas; el segundo puerto separa gestión o da redundancia |
| Switch | **Administrable** con VLAN 802.1Q, trunk y ≥ 1 puerto 2,5 GbE | Sin VLAN no se puede aislar redes |
| Router | VPN Multi-WAN, Gigabit, VLAN 802.1Q | Reemplaza la gestión de paquetes del router del ISP, que queda como puente |
| Módulo SFP | Fibra a RJ45 o adaptador RJ45 | Para conectar fibra del ISP al router |
| Cableado | Cat 5e mínimo; **Cat 6** para 2,5 GbE | Cables malos generan errores |

> [!note] Tráfico interno
> Si el proxy y la aplicación están en el **mismo servidor y la misma red virtual**, el tráfico entre ellos no sale por el cable. El enlace físico dimensiona solo el tráfico hacia afuera y hacia el almacenamiento.

### 3.6 Conexión a internet

| Parámetro | Requisito | Por qué |
|---|---|---|
| Velocidad | **500 Mbps–1 Gbps** para 50–100 simultáneos | Navegación ≈ 1–3 Mbps por usuario activo: 100 × 2 ≈ 200 Mbps; + 5 descargas de 50 Mbps ≈ 450 Mbps ⚠️ |
| Simetría | **Subida igual a la bajada** | Lo que importa son las respuestas que salen |
| IP pública | Fija o DDNS, **sin CGNAT**; o túnel (Cloudflare Tunnel, VPN) | Con CGNAT no hay conexiones entrantes |
| Latencia y estabilidad | Fibra con pocos cortes | Mide más la experiencia que el pico |
| Segunda salida | Opcional | Elimina el punto único de falla |

✅ Medido: plan contratado de 940 Mbps ([[Velocidad de conexión de internet]]). ❓ Falta confirmar la velocidad de **subida** real.

### 3.7 Energía y refrigeración

| Parámetro | Requisito | Por qué |
|---|---|---|
| Fuente | Consumo promedio al **30–60 %** de la nominal; **80 Plus Gold+** | Muy sobredimensionada trabaja al 10–15 % con menor eficiencia |
| Conectores | EPS 8 pines y SATA/PCIe suficientes | Error de compra común |
| UPS | Potencia en **W** ≥ **2× el consumo medido**; **onda sinusoidal pura**; línea interactiva u online | Fuentes con PFC activo pueden fallar con onda simulada |
| Autonomía | Para un **apagado ordenado** (5–10 min mínimo) | El UPS es para apagar bien, no para seguir horas |
| Apagado automático | Software tipo **NUT** | Sin él el corte es brusco |
| Refrigeración | Disipador según TDP, flujo frontal-trasero, filtros | CPU < 80 °C, discos 30–45 °C |
| Ruido | Ventiladores grandes y lentos | Suele estar en una vivienda |

**Consumo orientativo ⚠️:** reposo 60–90 W · carga media 100–150 W · pico 200–250 W.

```text
kWh/mes = potencia (kW) × 24 h × 30 días      Ejemplo: 0,1 kW × 720 h = 72 kWh/mes
```

> [!warning] Sugerencia
> Enchufe inteligente con medición entre la pared y el UPS, registrando una semana. Los equipos de red suman ~70–110 W más ([[01b Equipamiento de red#11. Energía de los equipos de red]]).

---

## 4. Reparto de recursos por servicio (64 GB)

> [!note] Propuesta. Reemplazá los valores por lo realmente asignado en tu servidor.

| Servicio | Tipo | vCPU | RAM | Por qué |
|---|---|---|---|---|
| Host del hipervisor | Host | - | 3–4 GB | Sistema base y gestión |
| Caché ZFS (ARC) | Host | - | hasta 8 GB (limitada) | Se limita a mano para no consumir la RAM de las VMs |
| Almacenamiento (NAS) | VM | 2 | 8 GB | ZFS necesita RAM para caché y metadatos |
| Nube de archivos | VM | 4 | 6–8 GB | PHP-FPM + BD + Redis. Es el servicio más pesado |
| CMS (WordPress, etc.) | VM o contenedor | 2–4 | 4 GB | Con caché de página reduce mucho la carga |
| Aplicación propia | VM | 2–4 | 5,8 GB asignados | ✅ **Medido: 1,3 GB de uso real** |
| Monitoreo (métricas y logs) | VM | 2 | 3–4 GB | Los logs crecen: definir retención |
| Servidor de backups | VM | 2 | 2–4 GB | La deduplicación consume RAM |
| Proxy inverso + DNS + salto de administración | LXC/VM | 1 c/u | 0,5–1 GB c/u | Livianos |
| **Total asignado** | | | **≈ 41–49 GB** | |
| **Libre** | | | **≈ 15–23 GB** | Margen para picos y crecimiento |

> [!warning] Corrección respecto a la nota original
> La nota original indicaba un total de 35–45 GB y 19–29 GB libres. Sumando las filas de la tabla el total da ≈ 41–49 GB, por lo que el margen libre baja a ≈ 15–23 GB (23–36 % de 64 GB: sigue dentro del 20–30 % recomendado). Además la guía de TrueNAS recomienda **16 GB** para la VM NAS ([[04 Almacenamiento#3.2 Recursos de la VM]]) frente a los 8 GB de esta tabla: si se sube a 16 GB el margen libre queda ajustado.

---

## 5. Niveles de escalado

| Nivel | Simultáneos | CPU | RAM | Disco VMs | Internet |
|---|---|---|---|---|---|
| **A: arranque** | hasta ~25 | 8 núcleos | 32 GB ECC | 500 GB–1 TB SSD | 300 Mbps simétrico |
| **B: objetivo** | 50 (picos 100) | 12–16 núcleos | **64 GB ECC** | 1 TB NVMe en espejo | 500 Mbps–1 Gbps simétrico |
| **C: crecimiento** | 100+ sostenidos | 2.º nodo o ≥ 24 núcleos | 128 GB ECC | 2 TB NVMe en espejo | 1 Gbps simétrico |

> [!warning] Los niveles B y C son estimaciones. Se confirman con la [[#7. Prueba de carga]].

---

## 6. Caso real de referencia

Configuración del autor, solo como contraste (no es una recomendación):

| Recurso | Valor |
|---|---|
| CPU | 14 núcleos / 28 hilos, 2,4–3,3 GHz, TDP 120 W |
| RAM | 32 GB ECC (en ampliación a 64 GB) |
| Disco VMs | NVMe ~1 TB (una sola unidad: la recomendación de esta nota es espejo) |
| Disco datos | 2 × HDD 4 TB en espejo |
| Fuente | 750 W (sobredimensionada) |
| Internet | 940 Mbps contratados |
| Usuarios | ✅ ~20 simultáneos |
| Consumo | ⚠️ ~100 W estimado, sin medir |

---

## 7. Prueba de carga

❓ **Hoy no hay mediciones bajo carga.** Se ejecuta **desde otra máquina** de la red local con **k6** (gratuita), contra un sitio propio y en horario controlado.

```javascript
// prueba.js: simula usuarios navegando un sitio propio
import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 20 },   // carga actual
    { duration: '5m', target: 50 },   // objetivo
    { duration: '5m', target: 100 },  // pico
    { duration: '2m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],      // menos de 1 % de errores
    http_req_duration: ['p(95)<1500'],   // 95 % responde en < 1,5 s
  },
};

export default function () {
  http.get('https://TU-SITIO.ejemplo.com/');
  sleep(Math.random() * 10 + 5);  // 5–15 s entre clics
}
```

Ejecutar: `k6 run prueba.js`. Qué registrar mientras corre (ver [[06 Monitoreo]]):

| Métrica | Umbral aceptable | Si se pasa, el cuello de botella es... |
|---|---|---|
| CPU del host | < 70 % sostenido | CPU |
| RAM disponible | > 20 % libre | RAM |
| Latencia de disco | < 10 ms | Disco |
| Tráfico de red | < 70 % del enlace | Red o internet |
| Errores HTTP | < 1 % | Aplicación o configuración |
| Tiempo de respuesta p95 | < 1,5 s | Cualquiera de los anteriores |

---

## 8. Checklist de compra

- [ ] El CPU soporta **virtualización, IOMMU y AES-NI**
- [ ] Placa y CPU soportan **ECC** y el tipo de módulo (RDIMM/UDIMM) coincide
- [ ] **≥ 4 ranuras de RAM** y se pueden ocupar **todos los canales**
- [ ] Discos de datos **CMR** (no SMR) y clase NAS
- [ ] Disco de VMs con **≥ 0,3 DWPD**
- [ ] **Puertos** SATA/M.2 suficientes para sistema, datos y backup
- [ ] **2 puertos de red** con chip bien soportado
- [ ] Switch **administrable con VLAN**
- [ ] Fuente con **conectores y eficiencia** adecuados
- [ ] UPS de **onda sinusoidal pura** con apagado automático
- [ ] **GPU básica temporal** si la plataforma no trae video
- [ ] Disipador y gabinete **a la medida del TDP**

> [!warning] Hardware usado
> Un solo servidor es un **punto único de falla**. Es aceptable para este tamaño, pero obliga a tener **backups probados** y un plan de reposición (pregunta 5).

---

## 9. Pendientes

- [ ] Completar la tabla de [[#4. Reparto de recursos por servicio (64 GB)]] con lo realmente asignado
- [ ] Medir el consumo real durante una semana
- [ ] Ejecutar la prueba de carga y pegar las capturas del monitoreo
- [ ] Ampliar la RAM a 64 GB y registrar el antes y después
- [ ] Confirmar la velocidad de **subida** real del enlace
- [ ] Reconciliar los Mbps de `[[01_sanmartin701]]` (300–500) con [[Velocidad de conexión de internet]] (750–1000)

## Referencias

`[[01_sanmartin701]]` · [[Velocidad de conexión de internet]] · [[Uso de memoria RAM por VMs]] · [[Topología red]]
