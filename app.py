from flask import Flask, render_template, request, jsonify, redirect, send_from_directory
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, set_access_cookies, unset_jwt_cookies
import db
import random
import string
from datetime import datetime
import pytz
import os
import re
import unicodedata
from werkzeug.utils import secure_filename

app = Flask(__name__)

app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'qrs')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Configuración JWT y Seguridad
app.config['SECRET_KEY'] = 'tu_secreto_super_seguro' 
app.config['JWT_SECRET_KEY'] = 'jwt_secreto_super_seguro' 
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
app.config['JWT_COOKIE_CSRF_PROTECT'] = False 
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 3600 

jwt = JWTManager(app)

# Imágenes del header de la pantalla de éxito (una se elige al azar en cada carga)
IMAGENES_HEADER_EXITO = [
    'jose_quinones.webp',
    'abraham_valdelomar.webp',
    'alfonso_ugarte.webp',
    'andres_avelino_caceres.webp',
    'francisco_bolognesi.webp',
    'jose_olaya.webp',
    'maria_parado_de_bellido.webp',
    'miguel_grau.webp',
    'pedro_paulet.webp',
    'santa_rosa_de_lima.webp',
]

def imagen_header_exito():
    return random.choice(IMAGENES_HEADER_EXITO)

ANUNCIOS_DIR = os.path.join(app.root_path, 'static', 'anuncios')
EXTENSIONES_ANUNCIO = ('.jpg', '.jpeg', '.png', '.webp', '.gif')

def imagen_anuncio_exito():
    try:
        if os.path.isdir(ANUNCIOS_DIR):
            anuncios = [
                f for f in os.listdir(ANUNCIOS_DIR)
                if f.lower().endswith(EXTENSIONES_ANUNCIO)
                and os.path.isfile(os.path.join(ANUNCIOS_DIR, f))
            ]
            if anuncios:
                return random.choice(anuncios)
    except Exception as e:
        print(f"Error listando anuncios: {e}")
    return None

class User:
    def __init__(self, id, username, email):
        self.id = id
        self.username = username
        self.email = email

def authenticate(username, password):
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT * FROM usuario WHERE (nombre = %s OR email = %s)", (username, username))
            user_data = cursor.fetchone()
        conexion.close()
        
        if user_data:
            if user_data['password'] == password:
                return User(user_data['id'], user_data['nombre'], user_data['email'])
    except Exception as e:
        print(f"Error auth: {e}")
    return None

def identity(payload):
    user_id = payload['sub']
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT * FROM usuario WHERE id = %s", (user_id,))
            user_data = cursor.fetchone()
        conexion.close()
        if user_data:
            return User(user_data['id'], user_data['nombre'], user_data['email'])
    except:
        pass
    return None

@jwt.unauthorized_loader
def unauthorized_callback(callback):
    if not request.path.startswith('/api/'):
        return redirect('/login', 302)
    return jsonify({'success': False, 'message': 'Acceso no autorizado'}), 401

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    if not request.path.startswith('/api/'):
        return redirect('/login', 302)
    return jsonify({'success': False, 'message': 'Token expirado'}), 401

@app.route('/api/check_user', methods=['POST'])
def check_user():
    data = request.get_json()
    identifier = data.get('identifier')
    if not identifier:
         return jsonify({'success': False, 'message': 'Ingrese usuario o email'}), 400
    
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT id FROM usuario WHERE nombre = %s OR email = %s", (identifier, identifier))
            user = cursor.fetchone()
        conexion.close()
        
        if user:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/get_user_qr', methods=['POST'])
def api_get_user_qr():
    data = request.get_json()
    identifier = data.get('identifier')
    if not identifier:
        return jsonify({'success': False})
        
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT miqr FROM usuario WHERE nombre = %s OR email = %s", (identifier, identifier))
            user = cursor.fetchone()
        conexion.close()
        
        if user and user.get('miqr'):
            return jsonify({'success': True, 'qr_url': f"/static/qrs/{user['miqr']}"})
        else:
            return jsonify({'success': True, 'qr_url': None})
    except Exception as e:
        print(f"Error api/get_user_qr: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/upload_qr', methods=['POST'])
@jwt_required(optional=True)
def api_upload_qr():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No se envió archivo'}), 400
    
    file = request.files['file']
    identifier = request.form.get('identifier')
    user_id_jwt = get_jwt_identity()
    
    if file.filename == '' or (not identifier and not user_id_jwt):
        return jsonify({'success': False, 'message': 'Datos incompletos'}), 400
        
    if file:
        try:
            conexion = db.obtener_conexion(con_dict=True)
            with conexion.cursor() as cursor:
                if user_id_jwt:
                    user_id = user_id_jwt
                else:
                    cursor.execute("SELECT id FROM usuario WHERE nombre = %s OR email = %s", (identifier, identifier))
                    user = cursor.fetchone()
                    if not user:
                        conexion.close()
                        return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
                    user_id = user['id']
                
            ext = os.path.splitext(file.filename)[1]
            if not ext:
                ext = '.png'
            filename = f"qr_user_{user_id}{ext}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            
            with conexion.cursor() as cursor:
                cursor.execute("UPDATE usuario SET miqr = %s WHERE id = %s", (filename, user_id))
                conexion.commit()
            conexion.close()
            
            return jsonify({'success': True, 'qr_url': f"/static/qrs/{filename}"})
        except Exception as e:
            print(f"Error api/upload_qr: {e}")
            return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/delete_qr', methods=['POST'])
@jwt_required()
def api_delete_qr():
    try:
        user_id = get_jwt_identity()
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("UPDATE usuario SET miqr = NULL WHERE id = %s", (user_id,))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error api/delete_qr: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/contactos_qr', methods=['GET'])
@jwt_required(optional=True)
def get_contactos_qr():
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            query = """
                SELECT c.id, c.nombres, c.num_celular, sc.qr_payload 
                FROM contacto c
                LEFT JOIN scan_contacto sc ON c.id = sc.contacto_id
                ORDER BY c.nombres ASC
            """
            cursor.execute(query)
            contactos = cursor.fetchall()
        conexion.close()
        return jsonify({'success': True, 'contactos': contactos})
    except Exception as e:
        print(f"Error api/contactos_qr: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/save_contacto_qr', methods=['POST'])
@jwt_required(optional=True)
def save_contacto_qr():
    data = request.get_json()
    contacto_id = data.get('contacto_id')
    payload = data.get('payload')
    
    if not contacto_id:
        return jsonify({'success': False, 'message': 'ID de contacto requerido'}), 400
        
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT id FROM scan_contacto WHERE contacto_id = %s", (contacto_id,))
            scan = cursor.fetchone()
            if scan:
                cursor.execute("UPDATE scan_contacto SET qr_payload = %s WHERE contacto_id = %s", (payload, contacto_id))
            else:
                cursor.execute("INSERT INTO scan_contacto (contacto_id, qr_payload, es_valido) VALUES (%s, %s, TRUE)", (contacto_id, payload))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error api/save_contacto_qr: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    identifier = data.get('identifier')
    password = data.get('password')
    
    if not identifier or not password:
         return jsonify({'success': False, 'message': 'Datos incompletos'}), 400

    user = authenticate(identifier, password)
    
    if user:
        access_token = create_access_token(identity=str(user.id))
        resp = jsonify({'success': True, 'user': user.username})
        set_access_cookies(resp, access_token)
        return resp
    else:
        return jsonify({'success': False, 'message': 'Clave incorrecta'}), 401

@app.route('/api/logout', methods=['POST'])
def api_logout():
    resp = jsonify({'success': True})
    unset_jwt_cookies(resp)
    return resp

@app.route('/api/yapear/realizar_pago', methods=['POST'])
@jwt_required()
def realizar_pago():
    data = request.get_json()
    contacto_id = data.get('contacto_id')
    monto = data.get('monto')
    mensaje = data.get('mensaje', '')
    
    # Validaciones básicas
    if not contacto_id or not monto:
        return jsonify({'success': False, 'message': 'Faltan datos'}), 400
    
    # Generar datos aleatorios
    cod_seguridad = ''.join(random.choices(string.digits, k=3))
    # Generar num_operacion aleatorio de 8 digitos (el script dice CHAR(8) NOT NULL UNIQUE)
    # Usaremos digitos aleatorios por simplicidad, o mezclado. La imagen de yape suele tener numeros.
    num_operacion = ''.join(random.choices(string.digits, k=8)) 

    # Usamos datetime.utcnow() explícitamente para guardar en UTC
    fecha_actual = datetime.utcnow()
    fecha_str = fecha_actual.strftime('%Y-%m-%d')
    hora_str = fecha_actual.strftime('%H:%M:%S')
    
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("""
                INSERT INTO pagos (contacto_id, monto, fecha, hora, cod_seguridad, num_operacion, mensaje) 
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (contacto_id, monto, fecha_str, hora_str, cod_seguridad, num_operacion, mensaje))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True, 'num_operacion': num_operacion})
    except Exception as e:
        print(f"Error pago: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/pago/<num_operacion>')
@jwt_required()
def api_obtener_pago(num_operacion):
    pago = None
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT p.*, c.nombres, c.num_celular, c.destino AS contacto_destino
                FROM pagos p 
                JOIN contacto c ON p.contacto_id = c.id 
                WHERE p.num_operacion = %s
            """, (num_operacion,))
            pago = cursor.fetchone()
        conexion.close()
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

    if pago:
        # Convertir a zona horaria de Perú al leer
        # Asumimos que la BD guarda en UTC (ya sea porque TiDB es UTC nativo o porque usamos utcnow())
        try:
            # Combinar fecha y hora
            fecha_bd = pago['fecha'] # date
            hora_bd = pago['hora']   # timedelta (pymysql)
            
            # Crear datetime ingenuo (naive)
            dt_naive = datetime.combine(fecha_bd, datetime.min.time()) + hora_bd
            
            # Asignar UTC
            dt_utc = pytz.utc.localize(dt_naive)
            
            # Convertir a Lima
            peru_tz = pytz.timezone('America/Lima')
            dt_peru = dt_utc.astimezone(peru_tz)
            
            # Extraer nueva fecha y hora
            f = dt_peru.date()
            h_time = dt_peru.time()
        except Exception as e:
            # Fallback si falla la conversion
            print(f"Error timezone conversion: {e}")
            f = pago['fecha']
            # h será usado abajo desde pago['hora'] si falla
            h_time = None

        meses = {1:'ene', 2:'feb', 3:'mar', 4:'abr', 5:'may', 6:'jun', 
                 7:'jul', 8:'ago', 9:'sep', 10:'oct', 11:'nov', 12:'dic'}
        
        # Formato de fecha
        fecha_fmt = f"{f.day} {meses[f.month]}. {f.year}"

        # Formato de hora
        if h_time:
            # Usamos el objeto time convertido
            hours = h_time.hour
            minutes = h_time.minute
        else:
            # Fallback a logica original con timedelta
            h = pago['hora']
            seconds = h.total_seconds()
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)

        ampm = 'p. m.' if hours >= 12 else 'a. m.' # Match image: "p. m."
        h12 = hours if hours <= 12 else hours - 12
        h12 = 12 if h12 == 0 else h12
        hora_fmt = f"{h12:02d}:{minutes:02d} {ampm}"
        
        cel = pago['num_celular']
        cel_masked = f"*** *** {str(cel)[-3:]}" if cel else None

        cod_seguridad = pago['cod_seguridad'] # Esto es string en DB

        return jsonify({
            'success': True,
            'pago': {
                'monto_fmt': f"{pago['monto']:.2f}",
                'nombres': pago['nombres'],
                'fecha_fmt': fecha_fmt,
                'hora_fmt': hora_fmt,
                'mensaje': pago['mensaje'],
                'cod_seguridad': list(cod_seguridad), # Lista para facil acceso por indice
                'celular_masked': cel_masked,
                'destino': pago['contacto_destino'],
                'num_operacion': pago['num_operacion']
            }
        })
    return jsonify({'success': False, 'message': 'No encontrado'}), 404

@app.route('/yapear/exito')
@app.route('/yapear/exito/')
@app.route('/yapear/exito/<num_operacion>')
@jwt_required()
def yapeo_exito(num_operacion=None):
    if not num_operacion:
        try:
            conexion = db.obtener_conexion(con_dict=True)
            with conexion.cursor() as cursor:
                cursor.execute("SELECT num_operacion FROM pagos ORDER BY fecha DESC, hora DESC LIMIT 1")
                latest = cursor.fetchone()
            conexion.close()
            if latest:
                return redirect(f"/yapear/exito/{latest['num_operacion']}")
        except Exception as e:
            print(f"Error cargando ultimo pago: {e}")
    return render_template('yapeo_exito.html', header_image=imagen_header_exito(), anuncio_image=imagen_anuncio_exito())

@app.route('/yapear/exito_edit')
@app.route('/yapear/exito_edit/')
@app.route('/yapear/exito_edit/<num_operacion>')
@jwt_required()
def yapeo_exito_edit(num_operacion=None):
    if not num_operacion:
        try:
            conexion = db.obtener_conexion(con_dict=True)
            with conexion.cursor() as cursor:
                cursor.execute("SELECT num_operacion FROM pagos ORDER BY fecha DESC, hora DESC LIMIT 1")
                latest = cursor.fetchone()
            conexion.close()
            if latest:
                return redirect(f"/yapear/exito_edit/{latest['num_operacion']}")
        except Exception as e:
            print(f"Error cargando ultimo pago: {e}")
    return render_template('yapeo_exito_edit.html', header_image=imagen_header_exito(), anuncio_image=imagen_anuncio_exito())

@app.route('/api/user')
@jwt_required()
def api_user():
    try:
        user_id = get_jwt_identity()
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT nombre_completo, saldo FROM usuario WHERE id = %s", (user_id,))
            user = cursor.fetchone()
        conexion.close()

        if user:
            full_name = user['nombre_completo'] if user['nombre_completo'] else ''
            parts = full_name.split()
            # Title case for name
            display_name = " ".join(parts[:2]).title()
            
            saldo = user['saldo']
            return jsonify({'name': display_name, 'saldo': float(saldo)})
        else:
            return jsonify({'name': 'Usuario', 'saldo': 0.00})
    except Exception as e:
        print(f"Error api/user: {e}")
        return jsonify({'name': 'Error', 'saldo': 0.00}), 500

@app.route('/')
@jwt_required()
def home():
    return render_template('home.html')

@app.route('/api/scan_contacto/assign', methods=['POST'])
@jwt_required()
def assign_qr():
    data = request.get_json()
    contacto_id = data.get('contacto_id')
    qr_payload = data.get('qr_payload')
    
    if not contacto_id or not qr_payload:
        return jsonify({'success': False, 'message': 'Datos incompletos'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Insertar la relación
            cursor.execute("INSERT INTO scan_contacto (contacto_id, qr_payload, es_valido) VALUES (%s, %s, TRUE)", (contacto_id, qr_payload))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error asignando QR: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/process_qr', methods=['POST'])
@jwt_required()
def process_qr():
    data = request.get_json()
    qr_payload = data.get('qr_data')
    
    if not qr_payload:
        return jsonify({'success': False, 'message': 'No se detectó información en el QR'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Buscar el payload en la tabla scan_contacto
            cursor.execute("SELECT contacto_id FROM scan_contacto WHERE qr_payload = %s", (qr_payload,))
            scan_result = cursor.fetchone()
        conexion.close()

        if scan_result:
            contacto_id = scan_result['contacto_id']
            # QR encontrado, redirigir a pagar
            return jsonify({
                'success': True,
                'redirect_url': f'/yapear/monto/{contacto_id}'
            })
        else:
            return jsonify({'success': False, 'message': 'Datos no coinciden (QR desconocido)'}), 404

    except Exception as e:
        print(f"Error procesando QR: {e}")
        return jsonify({'success': False, 'message': 'Error interno del servidor'}), 500

@app.route('/qr-scanner')
@jwt_required()
def qr_scanner():
    return render_template('qr_scanner.html')



@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/dinamic/<path:filename>')
def serve_dinamic(filename):
    return send_from_directory(os.path.join(app.root_path, 'dinamic'), filename)

@app.route('/login2')
def login2():
    return render_template('login2.html')

@app.route('/api/contactos', methods=['GET'])
@jwt_required()
def api_obtener_contactos():
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT * FROM contacto ORDER BY nombres ASC")
            contactos = cursor.fetchall()
        conexion.close()
        return jsonify({'success': True, 'contactos': contactos})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/yapear')
@jwt_required()
def yapear():
    return render_template('yapear.html')

@app.route('/perfil')
@jwt_required()
def perfil():
    nombre_completo = ""
    qr_url = "/static/miqr.png"
    try:
        user_id = get_jwt_identity()
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT nombre_completo, miqr FROM usuario WHERE id = %s", (user_id,))
            user = cursor.fetchone()
        conexion.close()
        if user:
            if user.get('nombre_completo'):
                nombre_completo = user['nombre_completo'].title()
            if user.get('miqr'):
                qr_url = f"/static/qrs/{user['miqr']}"
    except Exception as e:
        print(f"Error perfil: {e}")
    return render_template('perfil.html', nombre_completo=nombre_completo, qr_url=qr_url)

@app.route('/api/contacto/<int:contacto_id>')
@jwt_required()
def api_obtener_contacto(contacto_id):
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("SELECT * FROM contacto WHERE id = %s", (contacto_id,))
            contacto = cursor.fetchone()
        conexion.close()
        if contacto:
            return jsonify({'success': True, 'contacto': contacto})
        return jsonify({'success': False, 'message': 'Contacto no encontrado'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/yapear/monto')
@app.route('/yapear/monto/')
@app.route('/yapear/monto/<int:contacto_id>')
@jwt_required()
def yapear_monto(contacto_id=None):
    if not contacto_id:
        try:
            conexion = db.obtener_conexion(con_dict=True)
            with conexion.cursor() as cursor:
                cursor.execute("SELECT id FROM contacto ORDER BY id DESC LIMIT 1")
                latest = cursor.fetchone()
            conexion.close()
            if latest:
                return redirect(f"/yapear/monto/{latest['id']}")
        except Exception as e:
            print(f"Error cargando ultimo contacto: {e}")
        return redirect('/yapear')
    # La validación se hará vía API en el frontend
    return render_template('yapear_monto.html')

@app.template_filter('format_celular')
def format_celular(value):
    if not value or len(str(value)) != 9:
        return value
    v = str(value)
    return f"{v[:3]} {v[3:6]} {v[6:]}"

def formatear_nombre_contacto(nombre_raw):
    """Limpia números/símbolos/espacios, quita tildes y ñ->n, y formatea como 'Nombre1 Xxx*'."""
    if not nombre_raw:
        return ''
    raw = str(nombre_raw).strip()
    if re.fullmatch(r'[A-Z][a-z]* [A-Z][a-zA-Z ]{0,2}\*', raw):
        return raw
    sin_acentos = ''.join(
        ch for ch in unicodedata.normalize('NFD', raw)
        if not unicodedata.combining(ch)
    )
    partes = [
        ''.join(ch for ch in parte if ch.isascii() and ch.isalpha())
        for parte in sin_acentos.split()
    ]
    partes = [p.capitalize() for p in partes if p]
    if not partes:
        return ''
    nombre1 = partes[0]
    if len(partes) == 1:
        return nombre1
    resto = ' '.join(partes[1:])
    return f"{nombre1} {resto[:3]}*"

@app.route('/api/contactos/agregar', methods=['POST'])
@jwt_required()
def agregar_contacto():
    data = request.get_json()
    destino = data.get('destino', 'Yape')
    nombres_raw = data.get('nombres')
    celular = data.get('num_celular')
    qr_payload = data.get('qr_payload')
    
    if not nombres_raw:
        return jsonify({'success': False, 'message': 'Faltan datos'}), 400

    if destino == 'Yape':
        nombres = formatear_nombre_contacto(nombres_raw)
        if not nombres:
            return jsonify({'success': False, 'message': 'Por favor ingresa un nombre válido'}), 400
    else:
        nombres = nombres_raw
        
    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Validar duplicado si hay celular
            if celular:
                cursor.execute("SELECT id FROM contacto WHERE num_celular = %s", (celular,))
                if cursor.fetchone():
                    conexion.close()
                    return jsonify({'success': False, 'message': 'El número ya está registrado'}), 400
            
            cursor.execute("INSERT INTO contacto (nombres, num_celular, destino) VALUES (%s, %s, %s)", (nombres, celular, destino))
            new_id = cursor.lastrowid
            if qr_payload:
                cursor.execute(
                    "INSERT INTO scan_contacto (contacto_id, qr_payload, es_valido) VALUES (%s, %s, TRUE)",
                    (new_id, qr_payload)
                )
            conexion.commit()
        conexion.close()
        return jsonify({'success': True, 'id': new_id, 'qr_saved': bool(qr_payload)})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/contactos/editar', methods=['POST'])
@jwt_required()
def editar_contacto():
    data = request.get_json()
    c_id = data.get('id')
    nombres = data.get('nombres')
    celular = data.get('num_celular')
    destino = data.get('destino', 'Yape')
    
    if not c_id or not nombres:
        return jsonify({'success': False, 'message': 'Faltan datos'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Validar duplicado si hay celular nuevo y no es el mismo contacto
            if celular:
                cursor.execute("SELECT id FROM contacto WHERE num_celular = %s AND id != %s", (celular, c_id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'message': 'El número ya está registrado'}), 400

            cursor.execute("UPDATE contacto SET nombres = %s, num_celular = %s, destino = %s WHERE id = %s", (nombres, celular, destino, c_id))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/contactos/eliminar', methods=['POST'])
@jwt_required()
def eliminar_contacto():
    data = request.get_json()
    c_id = data.get('id')
    
    if not c_id:
        return jsonify({'success': False, 'message': 'ID de contacto requerido'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Eliminar pagos asociados (yapeos)
            cursor.execute("DELETE FROM pagos WHERE contacto_id = %s", (c_id,))
            # Eliminar escaneos de QR asociados
            cursor.execute("DELETE FROM scan_contacto WHERE contacto_id = %s", (c_id,))
            # Eliminar el contacto
            cursor.execute("DELETE FROM contacto WHERE id = %s", (c_id,))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error al eliminar contacto: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/destinos/editar', methods=['POST'])
@jwt_required()
def editar_destino():
    data = request.get_json()
    old_destino = data.get('old_destino')
    new_destino = data.get('new_destino')
    
    if not old_destino or not new_destino:
        return jsonify({'success': False, 'message': 'Datos incompletos'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("UPDATE contacto SET destino = %s WHERE destino = %s", (new_destino, old_destino))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error editando destino: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/destinos/eliminar', methods=['POST'])
@jwt_required()
def eliminar_destino():
    data = request.get_json()
    destino = data.get('destino')
    
    if not destino:
        return jsonify({'success': False, 'message': 'Destino requerido'}), 400

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            cursor.execute("UPDATE contacto SET destino = 'Yape' WHERE destino = %s", (destino,))
            conexion.commit()
        conexion.close()
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error eliminando destino: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/movements')
@jwt_required()
def api_movements():
    try:
        # Get user_id if needed, but current schema doesn't link payments to users explicitly properly 
        # (assuming single user context or user_id logic is implicit in future). 
        # For now, fetching all payments as per existing logic.
        
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            # Join with contato to get names
            cursor.execute("""
                SELECT p.num_operacion, p.monto, p.fecha, p.hora, c.nombres, c.destino AS contacto_destino, p.mensaje
                FROM pagos p
                JOIN contacto c ON p.contacto_id = c.id
                ORDER BY p.fecha DESC, p.hora DESC
                LIMIT 7
            """)
            pagos = cursor.fetchall()
        conexion.close()

        movements = []
        meses = {1:'ene.', 2:'feb.', 3:'mar.', 4:'abr.', 5:'may.', 6:'jun.', 
                 7:'jul.', 8:'ago.', 9:'sep.', 10:'oct.', 11:'nov.', 12:'dic.'} # Added dots as per image
        
        # Determine "Ayer"
        peru_tz = pytz.timezone('America/Lima')
        now_peru = datetime.now(peru_tz) # Current time in Peru
        today_date = now_peru.date()

        for p in pagos:
            # Timezone conversion logic (same as in api_obtener_pago)
            try:
                fecha_bd = p['fecha']
                hora_bd = p['hora']
                dt_naive = datetime.combine(fecha_bd, datetime.min.time()) + hora_bd
                dt_utc = pytz.utc.localize(dt_naive)
                dt_peru = dt_utc.astimezone(peru_tz)
                f = dt_peru.date()
                h_time = dt_peru.time()
            except:
                f = p['fecha']
                h_time = None # Fallback logic if needed, but using h_time for formatting

            # Date Formatting
            if f == today_date:
                date_str = "Hoy"
            elif (today_date - f).days == 1:
                date_str = "Ayer"
            else:
                # e.g. "04 feb. 2026"
                date_str = f"{f.day:02d} {meses[f.month]} {f.year}"

            # Time Formatting
            if h_time:
                hours = h_time.hour
                minutes = h_time.minute
                ampm = 'pm' if hours >= 12 else 'am'
                h12 = hours if hours <= 12 else hours - 12
                h12 = 12 if h12 == 0 else h12
                time_str = f"{h12}:{minutes:02d} {ampm}"
            else:
                time_str = ""
            
            # Determine separator
            if f == today_date or (today_date - f).days == 1:
                separator = " "
            else:
                separator = " - "

            full_date_str = f"{date_str}{separator}{time_str}" if time_str else date_str
            
            # Append message if exists (e.g. " - Recompensa...")
            if p['mensaje']:
                # Ensure it starts with " - " or just append
                # Based on mock: "Ayer 6:58 pm - Recompensas Gami..."
                full_date_str += f" - {p['mensaje']}"

            is_negative = True
            # Simple heuristic for demo: if message contains "Recompensas" or "Yape", maybe positive?
            # Or if amount is small and from Yape?
            if p['nombres'] == 'Yape' and ('Recompensas' in (p['mensaje'] or '') or p['monto'] < 1.0):
                is_negative = False

            movements.append({
                'num_operacion': p['num_operacion'],
                'title': p['nombres'], 
                'date': full_date_str,
                'amount': float(p['monto']),
                'currency': 'S/',
                'is_negative': is_negative,
                'destino': p['contacto_destino']
            })

        return jsonify({'success': True, 'movements': movements})

    except Exception as e:
        print(f"Error api/movements: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/movements/history')
@jwt_required()
def api_movements_history():
    days_filter = request.args.get('days', type=int)

    try:
        conexion = db.obtener_conexion(con_dict=True)
        with conexion.cursor() as cursor:
            if days_filter is not None:
                if days_filter == 0:
                    cursor.execute("""
                        SELECT p.num_operacion, p.monto, p.fecha, p.hora, c.nombres, c.destino AS contacto_destino, p.mensaje
                        FROM pagos p
                        JOIN contacto c ON p.contacto_id = c.id
                        WHERE p.fecha = CURRENT_DATE()
                        ORDER BY p.fecha DESC, p.hora DESC
                    """)
                else:
                    cursor.execute("""
                        SELECT p.num_operacion, p.monto, p.fecha, p.hora, c.nombres, c.destino AS contacto_destino, p.mensaje
                        FROM pagos p
                        JOIN contacto c ON p.contacto_id = c.id
                        WHERE p.fecha >= DATE_SUB(CURRENT_DATE(), INTERVAL %s DAY)
                        ORDER BY p.fecha DESC, p.hora DESC
                    """, (days_filter,))
            else:
                # Default behavior: last 2 months
                cursor.execute("""
                    SELECT p.num_operacion, p.monto, p.fecha, p.hora, c.nombres, c.destino AS contacto_destino, p.mensaje
                    FROM pagos p
                    JOIN contacto c ON p.contacto_id = c.id
                    WHERE p.fecha >= DATE_SUB(CURRENT_DATE(), INTERVAL 2 MONTH)
                    ORDER BY p.fecha DESC, p.hora DESC
                """)
            pagos = cursor.fetchall()
        conexion.close()

        movements_by_month = {}
        meses = {1:'Enero', 2:'Febrero', 3:'Marzo', 4:'Abril', 5:'Mayo', 6:'Junio', 
                 7:'Julio', 8:'Agosto', 9:'Septiembre', 10:'Octubre', 11:'Noviembre', 12:'Diciembre'}
        meses_short = {1:'ene.', 2:'feb.', 3:'mar.', 4:'abr.', 5:'may.', 6:'jun.', 
                       7:'jul.', 8:'ago.', 9:'sep.', 10:'oct.', 11:'nov.', 12:'dic.'}
        
        peru_tz = pytz.timezone('America/Lima')

        for p in pagos:
            try:
                fecha_bd = p['fecha']
                hora_bd = p['hora']
                dt_naive = datetime.combine(fecha_bd, datetime.min.time()) + hora_bd
                dt_utc = pytz.utc.localize(dt_naive)
                dt_peru = dt_utc.astimezone(peru_tz)
                f = dt_peru.date()
                h_time = dt_peru.time()
            except:
                f = p['fecha']
                h_time = None

            month_year = f"{meses[f.month]} {f.year}"
            if month_year not in movements_by_month:
                movements_by_month[month_year] = []

            date_str = f"{f.day:02d} {meses_short[f.month]} {f.year}"

            if h_time:
                hours = h_time.hour
                minutes = h_time.minute
                ampm = 'pm' if hours >= 12 else 'am'
                h12 = hours if hours <= 12 else hours - 12
                h12 = 12 if h12 == 0 else h12
                time_str = f"{h12}:{minutes:02d} {ampm}"
            else:
                time_str = ""

            full_date_str = f"{date_str} - {time_str}" if time_str else date_str

            if p['mensaje']:
                full_date_str += f" - {p['mensaje']}"

            is_negative = True
            if p['nombres'] == 'Yape' and ('Recompensas' in (p['mensaje'] or '') or p['monto'] < 1.0):
                is_negative = False

            # Custom name masking logic could go here if wanted, sticking to existing style for now
            title = p['nombres']

            movements_by_month[month_year].append({
                'num_operacion': p['num_operacion'],
                'title': title,
                'date': full_date_str,
                'amount': float(p['monto']),
                'currency': 'S/',
                'is_negative': is_negative
            })

        # Convert dictionary to ordered list structure
        result = [{'month_year': k, 'movements': v} for k, v in movements_by_month.items()]
        return jsonify({'success': True, 'history': result})

    except Exception as e:
        print(f"Error api/movements/history: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/movimientos')
@jwt_required()
def movimientos():
    return render_template('movimientos.html')

if __name__ == '__main__':
    # Ejecuta la aplicación en modo debug
    app.run(debug=True, port=5000)