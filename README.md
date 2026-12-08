# AstroMath Invaders

Videojuego web educativo retro-arcade inspirado en **Space Invaders (1978)** y **Galaga (1981)** que integra práctica matemática adaptativa, telemetría de aprendizaje y seguridad defensiva en Python 3.11+ y HTML5 Canvas.

---

## Problema que resuelve

La práctica tradicional de aritmética, álgebra básica y probabilidad suele resultar repetitiva y carece de retroalimentación inmediata. Cuando los ejercicios son demasiado simples generan desinterés; cuando superan el nivel actual del estudiante producen frustración.

**AstroMath Invaders** resuelve este problema combinando ráfagas breves de combate espacial a 60 FPS con estaciones matemáticas post-oleada, un **motor de dificultad adaptativa** (`difficulty_mod` en `[0.8, 1.3]`) y un **pipeline de telemetría** que detecta automáticamente el tema con menor dominio.

## Objetivo general

Construir, validar y desplegar una aplicación web educativa ligera y gratuita (FastAPI + HTML5 Canvas 2D + Pandas/NumPy) que integre mecánicas arcade clásicas, generación determinista de 30 niveles matemáticos, analítica de progreso y controles de seguridad AppSec.

## Público meta

- Estudiantes de secundaria, bachillerato y primeros semestres universitarios que desean fortalecer cálculo mental, despeje algebraico y razonamiento probabilístico.
- Docentes que buscan una herramienta web sin instalación para diagnosticar áreas de oportunidad por tema.

---

## Mecánica de Juego y Sectores Matemáticos

1. **Combate Space Invaders / Galaga:** Movimiento lateral, disparos láser con efectos procedurales (Web Audio API), formaciones descendentes, interceptores en picada y OVNIs bonus.
2. **Estación Matemática Post-Oleada:** Al despejar cada oleada, el jugador resuelve un reto acorde a su sector y nivel para sumar bonos, encadenar rachas y activar pistas suaves no punitivas en caso de error.
3. **Tres Sectores de 10 Niveles (30 niveles totales):**
   - **Básico (Aritmética):** Sumas, restas, multiplicaciones, divisiones exactas y jerarquía de operaciones.
   - **Intermedio (Álgebra Básica):** Simplificación de expresiones y ecuaciones lineales con solución única garantizada.
   - **Avanzado (Probabilidad y Estadística Básica):** Probabilidad clásica acotada estrictamente a `[0, 1]`, media y mediana.
4. **Reporte Analítico Final:** Clasifica el rendimiento por Índice de Dominio (`Principiante: 0–49`, `En Progreso: 50–79`, `Comandante Matemático: 80–100`) con recomendación dirigida al tema más débil.

---

## Arquitectura del Repositorio

```text
astromath-invaders/
├── src/
│   ├── __init__.py            # Inicialización del paquete Python
│   ├── app.py                 # Servidor FastAPI, lifespan y endpoints REST
│   ├── math_generator.py      # Generador de 30 niveles y evaluador seguro sin eval()
│   ├── adaptive_engine.py     # Control de difficulty_mod en [0.8, 1.3] y oleadas
│   ├── data_pipeline.py       # Telemetría CSV (15 columnas), limpieza y analítica
│   └── validators.py          # Sanitización XSS, parseo AST seguro y guardrails LLM
├── templates/
│   └── index.html             # Interfaz principal y panel analítico retro-neón
├── static/
│   ├── style.css              # Estilos dark-mode responsivos
│   ├── game.js                # Motor HTML5 Canvas 2D (60 FPS) y Web Audio API
│   └── copy.json              # Microcopy pedagógico y mensajes de cabina en español
├── data/                      # Almacenamiento local de telemetry.csv y datos de sesión
├── tests/
│   ├── test_game.py           # Estrés (3,000 retos), motor adaptativo, pipeline y API
│   └── test_security.py       # Pruebas AppSec (XSS, 1/0, NaN, 10k chars, prompt injection)
├── requirements.txt           # Dependencias fijadas de Python 3.11+
├── .gitignore                 # Exclusiones de entorno virtual, cachés y temporales
└── README.md                  # Documentación oficial del proyecto
```

---

## Instalación Local Paso a Paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/Fran020917/astromath-invaders.git
cd astromath-invaders
```

### 2. Crear y activar el entorno virtual (Python 3.11+)

En **Windows (PowerShell)**:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

En **Linux / macOS**:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Ejecutar el servidor local

```bash
uvicorn src.app:app --host 127.0.0.1 --port 8000 --reload
```

Abre http://127.0.0.1:8000 en tu navegador. La documentación interactiva de la API está disponible en http://127.0.0.1:8000/docs.

---

## Ejecución de Pruebas (`pytest`)

Ejecuta toda la suite de calidad y seguridad desde la raíz del proyecto:

```bash
pytest tests/ -v --durations=5
```

Para ejecutar módulos individuales:

```bash
pytest tests/test_game.py -v
pytest tests/test_security.py -v
```

---

## Guía de Despliegue Web (Gratuito)

### Opción A: Render (Web Service Python)

1. Sube este repositorio a GitHub.
2. En [Render](https://render.com), crea un nuevo **Web Service** conectado a tu repositorio.
3. Configura los comandos:
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn src.app:app --host 0.0.0.0 --port $PORT`
4. Haz clic en **Deploy Web Service**.

### Opción B: Hugging Face Spaces

1. Crea un Space nuevo en [Hugging Face Spaces](https://huggingface.co/spaces) con SDK **Docker** (plantilla *Blank*).
2. Configura el comando de arranque exponiendo el puerto `7860`:
   ```bash
   uvicorn src.app:app --host 0.0.0.0 --port 7860
   ```
3. Vincula o sube el contenido del repositorio al Space y espera a que el estado cambie a **Running**.

---

## Orquestación de Herramientas de IA

| Fase | Herramienta de IA | Entregable en el Proyecto | Validación Técnica |
| :--- | :--- | :--- | :--- |
| **Arquitectura y Backend** | Gemini (Google AI Pro) | `src/app.py`, `math_generator.py`, `adaptive_engine.py`, `data_pipeline.py` y `validators.py`. | Pruebas locales con Uvicorn y suite `pytest`. |
| **Dirección de Arte** | Nano Banana (Google AI Pro) | Prompts de Key Art 16:9, Sprite Sheet 16-bit sobre `#000000`, 3 fondos por sector y mockup UI/UX. | Contraste en Canvas y recorte *Nearest Neighbor*. |
| **Audio y Música** | Lyria 3 + Web Audio API | Loop synthwave/chiptune de 30 s (120 BPM) y 7 efectos procedurales sin latencia en `static/game.js`. | Pruebas de mezcla y desbloqueo de `AudioContext`. |
| **UX Writing Pedagógico** | Gemini (Google AI Pro) | Microcopy completo en español neutro (`static/copy.json`) con tono arcade motivador. | Validación JSON y límite de 18 palabras por feedback. |
| **QA, AppSec y Guardrails** | Gemini + `pytest` | `tests/test_game.py` (3,000 retos), `tests/test_security.py` y System Prompt anti-inyección. | Ejecución determinista en `< 5 s` sin errores 500. |