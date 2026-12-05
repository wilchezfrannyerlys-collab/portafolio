import os
import psycopg
from google import genai
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters
from telebot import apihelper
apihelper.CONNECT_TIMEOUT = 60
from dotenv import load_dotenv


load_dotenv()
import os
from dotenv import load_dotenv

# Carga las variables del archivo .env al entorno del sistema
load_dotenv()


def obtener_token() -> str:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ValueError(
           "BOT_TOKEN"
        )
    return token


if __name__ == "__main__":
    token = obtener_token()
    # Muestra solo los primeros y últimos caracteres por seguridad
    token_oculto = f"{token[:6]}...{token[-4:]}" if len(token) > 10 else "***"
    print(f"Token cargado correctamente: {token_oculto}")

# Cliente oficial de Gemini (lee automáticamente GEMINI_API_KEY)
ai_client = genai.Client()


def get_connection() -> psycopg.Connection:
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("Falta la variable de entorno DATABASE_URL.")
    return psycopg.connect(db_url)


def init_db() -> None:
    """Crea las tablas en PostgreSQL si aún no existen."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS usuarios (
                    user_id BIGINT PRIMARY KEY,
                    nombre TEXT,
                    username TEXT
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS notas (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    contenido TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES usuarios (user_id)
                )
                """
            )
        conn.commit()


def registrar_usuario(user_id: int, nombre: str, username: str | None) -> None:
    """Inserta el usuario o actualiza sus datos si ya existe."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO usuarios (user_id, nombre, username)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    nombre = EXCLUDED.nombre,
                    username = EXCLUDED.username
                """,
                (user_id, nombre, username),
            )
        conn.commit()


def guardar_nota(user_id: int, contenido: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO notas (user_id, contenido) VALUES (%s, %s)",
                (user_id, contenido),
            )
        conn.commit()


def obtener_notas(user_id: int) -> list[tuple[int, str]]:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, contenido FROM notas WHERE user_id = %s ORDER BY id DESC",
                (user_id,),
            )
            return cursor.fetchall()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    registrar_usuario(user.id, user.first_name, user.username)
    await update.message.reply_text(
        f"¡Hola, {user.first_name}! Tu bot está conectado a PostgreSQL y Gemini.\n"
        "Escribe /ayuda para ver los comandos o envíame cualquier pregunta."
    )


async def ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Comandos disponibles:\n"
        "/start - Iniciar el bot\n"
        "/ayuda - Mostrar este mensaje\n"
        "/guardar <texto> - Guardar una nota en PostgreSQL\n"
        "/notas - Ver tus notas guardadas\n\n"
        "Cualquier otro mensaje se lo enviaré a Gemini para responderte."
    )


async def guardar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    registrar_usuario(user.id, user.first_name, user.username)

    texto = " ".join(context.args).strip()
    if not texto:
        await update.message.reply_text("Uso correcto: /guardar Comprar café")
        return

    guardar_nota(user.id, texto)
    await update.message.reply_text("Nota guardada en PostgreSQL.")


async def notas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    registrar_usuario(user.id, user.first_name, user.username)

    filas = obtener_notas(user.id)
    if not filas:
        await update.message.reply_text("Aún no tienes notas guardadas.")
        return

    respuesta = "Tus notas:\n" + "\n".join(f"• #{nota_id}: {contenido}" for nota_id, contenido in filas)
    await update.message.reply_text(respuesta)


async def responder_con_gemini(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    registrar_usuario(user.id, user.first_name, user.username)

    prompt = update.message.text
    try:
        response = await ai_client.aio.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
        )
        texto_respuesta = response.text or "No pude generar una respuesta."
    except Exception as e:
        texto_respuesta = f"Error al consultar Gemini: {e}"

    await update.message.reply_text(texto_respuesta[:4096])


def main() -> None:
    token = obtener_token()
    if not token:
        raise ValueError("Falta la variable de entorno BOT_TOKEN.")
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("Falta la variable de entorno GEMINI_API_KEY.")

    init_db()

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("Hola", Hola))
    app.add_handler(CommandHandler("ayuda", ayuda))
    app.add_handler(CommandHandler("guardar", guardar))
    app.add_handler(CommandHandler("notas", notas))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, responder_con_gemini))

    print("Bot_app encendido")
    app.run_polling()



from flask import Flask
app= Flask(__name__)
@app.route("/")
def inicio():
 return "OK - Backend activo", 200

if __name__ == "__main__":
    main()

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    mensaje = (data.get("mensaje") or "").strip()
    user_id = data.get("user_id")

if not mensage:
    return jsonify({"respuesta": "Escribe un mensaje para comenzar."}), 400

try:
    #Llama aqui a tu funcion ya existente en main.py que usa gemini
    #Ejemplo: respuesta_bot = responder(mensaje, user_id)
    return jsonify({"respuesta": respuesta_bot}), 200
except Exception as e:
    return jsonify({"respuesta":f"Error al procesar el mensaje: {str(e)}"}), 500
    
