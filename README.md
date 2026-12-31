# Pruebas de interfaz y diagnóstico de PCB
 
## Contenido
 
- [Cómo realizar pruebas de interfaz](#cómo-realizar-pruebas-de-interfaz)
- [Diagnóstico de la PCB (`debug_pcb.c`)](#diagnóstico-de-la-pcb-debug_pcbc)
 
---
 
## Cómo realizar pruebas de interfaz
 
### 1. Crear la carpeta del proyecto
 
Abre una terminal y ejecuta:
 
```powershell
mkdir C:\Proyectos\Mundial
```
 
### 2. Copiar el archivo
 
Desde el Explorador de archivos, copia el archivo `.py` que vas a probar dentro de esa carpeta.
 
### 3. Abrir la terminal en VS Code
 
Abre el archivo en VS Code, haz clic derecho y selecciona **Run Python > Run Python File in Terminal**. En esa terminal, entra a la carpeta:
 
```powershell
cd C:\Proyectos\Mundial
```
 
### 4. Preparar el entorno y ejecutar
 
**4.1** Crear un entorno virtual, para no modificar la instalación global de Python:
 
```powershell
& "$env:USERPROFILE\.local\bin\python3.14.exe" -m venv .venv
```
 
**4.2** Instalar las librerías necesarias:
 
```powershell
.\.venv\Scripts\python.exe -m pip install numpy Pillow PyQt5 pyserial
```
 
**4.3** Ejecutar el programa (cambia `NOMBRE_ARCHIVO.py` por el nombre real):
 
```powershell
.\.venv\Scripts\python.exe NOMBRE_ARCHIVO.py
```
 
### 5. Probar cambios
 
Si modificas el código, guarda con <kbd>Ctrl</kbd> + <kbd>S</kbd> y repite el paso **4.3**.
 
---
 
## Diagnóstico de la PCB (`debug_pcb.c`)
 
> Recomendaciones generadas con Claude.
 
`debug_pcb.c` es un programa de diagnóstico que corre en el **STM32** y revisa la placa bloque por bloque:
 
- LEDs y buzzer
- Sensores: BMI088, BMM350, BME680 e INA228
- LoRa y GPS
- Motores (solo si se activa la prueba)
 
### Antes de cargarlo
 
> [!WARNING]
> Revisa la placa con un multímetro antes de alimentarla.
 
1. Sin batería, comprueba que no haya corto entre 3.3 V, 1.8 V o batería y GND.
2. Al alimentar por primera vez, usa una fuente con límite de corriente y mide las líneas de 3.3 V y 1.8 V.
 
### Cómo usarlo
 
1. Agrega `debug_pcb.c` al proyecto de CubeMX.
2. En el `main`, después de las inicializaciones, llama `Debug_PCB();` en lugar del código de la misión.
3. Activa `-u _printf_float` en el enlazador.
4. Revisa los resultados en la variable `dbg` con el ST-Link (*Live Expressions*) o en la consola de la interfaz, si el LoRa funciona.
 
### Cómo leer el resultado
 
| Indicador | Significado |
|---|---|
| `1` | Correcto |
| `0` | Falló: revisa alimentación, soldadura y pines del componente |
| `LED_ERROR` encendido | Falló algún sensor o enlace |
| `GPS=1` | Llegan datos, pero no confirma que ya tenga posición |
| `SDpin` | Nivel del detector: compáralo con y sin tarjeta |
 
### Prueba de motores
 
> [!CAUTION]
> Levanta las ruedas antes de activar esta prueba.
 
Cambia `PROBAR_MOTORES` a `1`. Los motores giran uno por uno, así que anota cuál es cada uno y su sentido de giro. Si `FAULT` es distinto de `0`, apaga y revisa el driver.
