from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from pypdf import PdfReader, PdfWriter
import io, json, zipfile

app = Flask(__name__)
CORS(app)

FORM_PATTERNS = ['D21', 'D22', 'D1', 'D2', 'D4', 'D5']

def identify_form(filename):
    n = filename.lower().replace(' ', '_')
    if 'd_2_1' in n or 'd.2.1' in n or 'd21' in n: return 'D21'
    if 'd_2_2' in n or 'd.2.2' in n or 'd22' in n: return 'D22'
    if ('d_1' in n or 'd.1' in n) and 'd_2' not in n and 'd_4' not in n and 'd_5' not in n: return 'D1'
    if ('d_2' in n or 'd.2' in n or '/d2' in n or '_d2' in n) and 'd21' not in n and 'd22' not in n: return 'D2'
    if 'd_4' in n or 'd.4' in n or 'd4' in n: return 'D4'
    if 'd_5' in n or 'd.5' in n or 'd5' in n: return 'D5'
    return None

OUTPUT_NAMES = {
    'D1': 'D_1_ausgefuellt.pdf', 'D2': 'D_2_ausgefuellt.pdf',
    'D21': 'D_2_1_ausgefuellt.pdf', 'D22': 'D_2_2_ausgefuellt.pdf',
    'D4': 'D_4_ausgefuellt.pdf', 'D5': 'D_5_ausgefuellt.pdf',
}

def fill_pdf(pdf_bytes, fields):
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter()
    writer.append(reader)
    for page in writer.pages:
        try:
            writer.update_page_form_field_values(page, fields)
        except:
            pass
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()

def fields_d1(d):
    return {
        'VU.FT_A1_B__L_': d.get('name',''),
        'VU.FT_A3_B__L_': d.get('datum',''),
        'VU.FT_A2_B__L_': d.get('unterzeichner','').upper(),
    }

def fields_d2(d):
    return {
        'VU.BIETERTYP_B__L_': 'Bieter:',
        'VU.KOPF_BIETER_B__L_': d.get('name',''),
        'VU.CHECK1_B__L_': '/Ja',
        'VU.FT_A1_B__L_': d.get('name',''),
        'VU.FT_A2_B__L_': d.get('rechtsform',''),
        'VU.FT_A3_B__L_': d.get('strasse',''),
        'VU.FT_A4_B__L_': d.get('plz_ort',''),
        'VU.FT_A5_B__L_': d.get('telefon',''),
        'VU.FT_A6_B__L_': d.get('fax',''),
        'VU.FT_A7_B__L_': d.get('email',''),
        'VU.FT_A8_B__L_': d.get('kontakt',''),
        'KMU.CHECK1_B__L_': '/Off',
        'BEVB.CHECK1_B__L_': '/Off',
    }

def fields_d21(d):
    return {
        'VU.BIETERTYP_B__L_': 'Bieter:',
        'VU.KOPF_BIETER_B__L_': d.get('name',''),
        'VU.FK1_B__L_': '/0',
        'VU.FTBIG_B__L_': d.get('regtext',''),
    }

def fields_d22(d):
    return {
        'VU.BIETERTYP_B__L_': 'Bieter:',
        'VU.KOPF_BIETER_B__L_': d.get('name',''),
        'VU.CHECK1A_B__L_': '/Ja',
    }

def fields_d4(d):
    return {
        'VU.BIETERTYP_B__L_': 'Bieter:',
        'VU.KOPF_BIETER_B__L_': d.get('name',''),
        'PROVIDER': '/1',
        'o2': '/Ja',
        'Text3': '14.08.2007',
        'o3': '/Ja',
        'Text4': '01.08.2008',
        'VU.FT_B1_B__L_': d.get('prov_sw',''),
        'VU.FT_B2_B__L_': d.get('prov_name',''),
        'VU.FT_B3_B__L_': d.get('prov_rf',''),
        'VU.FT_B4_B__L_': d.get('prov_str',''),
        'VU.FT_B5_B__L_': d.get('prov_plz',''),
        'VU.FT_B6_B__L_': d.get('prov_ap',''),
        'VU.FT_B7_B__L_': d.get('prov_tel',''),
        'VU.FT_B8_B__L_': d.get('prov_fax',''),
        'VU.FT_B9_B__L_': d.get('prov_email',''),
    }

def fields_d5(d):
    return {
        'VU.BIETERTYP_B__L_': 'Bieter:',
        'VU.KOPF_BIETER_B__L_': d.get('name',''),
    }

FIELD_FNS = {
    'D1': fields_d1, 'D2': fields_d2, 'D21': fields_d21,
    'D22': fields_d22, 'D4': fields_d4, 'D5': fields_d5,
}

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

@app.route('/fill', methods=['POST'])
def fill():
    try:
        profil = json.loads(request.form.get('profil', '{}'))
        profil['datum'] = request.form.get('datum', profil.get('datum',''))
        profil['unterzeichner'] = request.form.get('unterzeichner', profil.get('unterzeichner',''))

        files = request.files.getlist('pdfs')
        if not files:
            return jsonify({'error': 'Keine PDFs hochgeladen'}), 400

        zip_buf = io.BytesIO()
        count = 0
        with zipfile.ZipFile(zip_buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                key = identify_form(f.filename)
                if not key:
                    continue
                filled = fill_pdf(f.read(), FIELD_FNS[key](profil))
                zf.writestr(OUTPUT_NAMES[key], filled)
                count += 1

        if count == 0:
            return jsonify({'error': 'Keine BA-Formulare erkannt'}), 400

        zip_buf.seek(0)
        name = profil.get('name','Ausgabe').replace(' ','_')[:30]
        datum = profil.get('datum','').replace('.','-')
        return send_file(zip_buf, mimetype='application/zip',
                        as_attachment=True,
                        download_name=f'BA_{name}_{datum}.zip')
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
