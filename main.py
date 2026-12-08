import os
import psycopg
from dotenv import load_dotenv
from google import genai
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()


def obtener_token() -> str:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("Falta la variable de entorno BOT_TOKEN.")
    return token


def obtener_gemini_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("Falta la variable de entorno GEMINI_API_KEY.")
    return api_key


def get_connection() -> psycopg.Connection:
    db_url = os.getenv("DATABASE_URL", "").strip()
    if not db_url:
        raise ValueError("Falta la variable de entorno DATABASE_URL.")

    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)

    if "sslmode=" not in db_url:
        sep = "&" if "?" in db_url else "?"
        db_url = f"{db_url}{sep}sslmode=require"

    return psycopg.connect(db_url, connect_timeout=10)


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
             
        conn.commit()
        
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


def registrar_usuario(user_id: int, nombre: str | None, username: str | None) -> None:
    """Inserta el usuario o actualiza sus datos si ya existe."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO usuarios (user_id, nombre, username)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET nombre = EXCLUDED.nombre, username = EXCLUDED.username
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


async def enviar_fragmentos(update: Update, texto: str, tamano: int = 4096) -> None:
    if not update.message:
        return
    for i in range(0, len(texto), tamano):
        await update.message.reply_text(texto[i : i + tamano])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    registrar_usuario(user.id, user.first_name, user.username)
    await update.message.reply_text(
        f"¡Hola, {user.first_name}! Tu bot está conectado a PostgreSQL y Gemini.\n"
        "Escribe /ayuda para ver los comandos o envíame cualquier pregunta."
    )


async def ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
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
    if not user or not update.message:
        return
    registrar_usuario(user.id, user.first_name, user.username)
    args = context.args or []
    texto = " ".join(args).strip()
    if not texto:
        await update.message.reply_text("Uso correcto: /guardar Comprar café")
        return
    guardar_nota(user.id, texto)
    await update.message.reply_text("Nota guardada en PostgreSQL.")


async def notas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    registrar_usuario(user.id, user.first_name, user.username)
    filas = obtener_notas(user.id)
    if not filas:
        await update.message.reply_text("Aún no tienes notas guardadas.")
        return
    respuesta = "Tus notas:\n" + "\n".join(
        f"• #{nota_id}: {contenido}" for nota_id, contenido in filas
    )
    await enviar_fragmentos(update, respuesta)


async def responder_con_gemini(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message or not update.message.text:
        return
    registrar_usuario(user.id, user.first_name, user.username)
    prompt = update.message.text
    ai_client: genai.Client = context.bot_data["ai_client"]

    try:
        response = await ai_client.aio.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
        )
        texto_respuesta = response.text or "No pude generar una respuesta."
    except Exception as e:
        texto_respuesta = f"Error al consultar Gemini: {e}"

    await enviar_fragmentos(update, texto_respuesta)


def main() -> None:
    token = obtener_token()
    api_key = obtener_gemini_api_key()
    init_db()

    app = ApplicationBuilder().token(token).build()
    app.bot_data["ai_client"] = genai.Client(api_key=api_key)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ayuda", ayuda))
    app.add_handler(CommandHandler("guardar", guardar))
    app.add_handler(CommandHandler("notas", notas))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, responder_con_gemini)
    )

    print("Bot encendido")
    app.run_polling()


if __name__ == "__main__":
    main()
