from flask import Flask, render_template, request, session, send_file
import fitz  # PyMuPDF
import os
import json
import io
import re
from docx import Document
import google.generativeai as genai
from flask import render_template_string
import pdfkit
import io
from flask import send_file


genai.configure(api_key="AIzaSyDs9YPEqFHpkQXaFRUQLdEio6_nD56n5CI")
model = genai.GenerativeModel(model_name="models/gemini-1.5-flash-latest")

app = Flask(__name__)
app.secret_key = "1654654"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def extract_text_from_pdf(file_path):
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text

def clean_json_response(response_text):
    """Clean Gemini's response to extract valid JSON"""
    # Remove markdown code blocks
    cleaned = re.sub(r'```json\s*', '', response_text)
    cleaned = re.sub(r'```\s*', '', cleaned)
    
    # Find the first { or [
    json_start = -1
    for i, char in enumerate(cleaned):
        if char in '{[':
            json_start = i
            break
    
    if json_start == -1:
        raise ValueError("No JSON object found")
    
    # Count braces/brackets to find the correct end
    cleaned = cleaned[json_start:]
    brace_count = 0
    bracket_count = 0
    
    for i, char in enumerate(cleaned):
        if char == '{':
            brace_count += 1
        elif char == '}':
            brace_count -= 1
        elif char == '[':
            bracket_count += 1
        elif char == ']':
            bracket_count -= 1
        
        # When counts reach 0, we found the end of the JSON
        if brace_count == 0 and bracket_count == 0:
            return cleaned[:i + 1].strip()
    
    # If we get here, JSON wasn't properly closed
    raise ValueError("JSON object not properly closed")

def get_updated_resume(resume_text, jd_text):
    prompt = f"""
    Return ONLY a valid JSON object with no additional text, explanations, or markdown formatting.

    Create a professional resume based on this job description and resume:

    --- My Resume ---
    {resume_text}

    --- Job Description ---
    {jd_text}

    Return exactly this JSON structure:
    {{
        "name": "Full Name",
        "email": "email@example.com",
        "phone": "phone number",
        "summary": "professional summary",
        "skills": ["skill1", "skill2"],
        "experience": [{{"company": "Company", "role": "Role", "duration": "Duration", "description": "Description"}}],
        "education": [{{"degree": "Degree", "institution": "School", "dates": "Dates", "details": "Details"}}],
        "projects": [{{"title": "Project", "year": "Year", "description": "Description"}}]
    }}

    Return only the JSON, no other text.
    """
    response = model.generate_content(prompt)
    return response.text

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        resume_file = request.files.get("resume")
        jd_file = request.files.get("jd_pdf")
        jd_text = request.form.get("jd_text")

        if not resume_file:
            return "Resume PDF required"

        resume_path = os.path.join(UPLOAD_FOLDER, resume_file.filename)
        resume_file.save(resume_path)
        resume_text = extract_text_from_pdf(resume_path)

        if jd_file and jd_file.filename:
            jd_path = os.path.join(UPLOAD_FOLDER, jd_file.filename)
            jd_file.save(jd_path)
            jd_text = extract_text_from_pdf(jd_path)
        elif not jd_text:
            return "Please provide Job Description (PDF or text)"

        updated_resume = get_updated_resume(resume_text, jd_text)
        session["updated_resume"] = updated_resume
        return render_template("index.html", updated_resume=updated_resume)

    return render_template("index.html")

@app.route("/template", methods=["GET", "POST"])
def template_choose():
    if request.method == "POST":
        updated_resume = session.get("updated_resume")
        if not updated_resume:
            return "No resume data found. Please generate a resume first."

        try:
            cleaned_json = clean_json_response(updated_resume)
            resume_data = json.loads(cleaned_json)
        except Exception as e:
            return f"Error parsing resume data: {str(e)}<br><br>Raw response:<br><pre>{updated_resume}</pre>"

        template_data = {
            "name": resume_data.get("name", ""),
            "email": resume_data.get("email", ""),
            "phone": resume_data.get("phone", ""),
            "address": "",
            "website": "",
            "summary": resume_data.get("summary", ""),
            "work_experience": [
                {
                    "title": exp.get("role", ""),
                    "company": exp.get("company", ""),
                    "dates": exp.get("duration", ""),
                    "achievements": exp.get("description", "").split("\n") if isinstance(exp.get("description"), str) else exp.get("description", [])
                } for exp in resume_data.get("experience", [])
            ],
            "projects": [
                {
                    "title": proj.get("title", ""),
                    "year": proj.get("year", ""),
                    "details": proj.get("description", "").split("\n") if isinstance(proj.get("description"), str) else proj.get("description", [])
                } for proj in resume_data.get("projects", [])
            ],
            "education": [
                {
                    "degree": edu.get("degree", ""),
                    "institution": edu.get("institution", ""),
                    "dates": edu.get("dates", ""),
                    "details": edu.get("details", "").split("\n") if isinstance(edu.get("details"), str) else edu.get("details", [])
                } for edu in resume_data.get("education", [])
            ],
            "additional": {
                "technical_skills": ", ".join(resume_data.get("skills", [])),
                "languages": resume_data.get("languages", ""),
                "certifications": resume_data.get("certifications", ""),
                "awards": resume_data.get("awards", "")
            }
        }

        return render_template("resume1.html", **template_data)

    return render_template("resume1.html")



@app.route("/download", methods=["POST"])
def download_pdf():
    try:
        # Get the resume data from session
        updated_resume = session.get("updated_resume")
        
        if not updated_resume:
            return "No resume data found. Please generate a resume first."
        
        # Clean and parse the JSON
        cleaned_json = clean_json_response(updated_resume)
        resume_data = json.loads(cleaned_json)
        
        # Your existing HTML template (from the file you showed)
        html_template = """""
        <!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ name }} - Resume</title>
  <style>
    * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Arial', sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 40px 20px;
            background-color: #fff;
        }

        .header {
            text-align: center;
            margin-bottom: 30px;
        }

        .name {
            font-size: 2.5rem;
            font-weight: bold;
            color: #8B5A96;
            letter-spacing: 2px;
            margin-bottom: 10px;
        }

        .contact-info {
            font-size: 0.9rem;
            color: #666;
            margin-bottom: 5px;
        }

        .divider {
            height: 2px;
            background-color: #8B5A96;
            margin: 30px 0;
        }

        .section {
            margin-bottom: 30px;
        }

        .section-title {
            font-size: 1.1rem;
            font-weight: bold;
            color: #8B5A96;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 15px;
        }

        .summary-text {
            font-size: 0.95rem;
            line-height: 1.7;
            text-align: justify;
        }

        .job {
            margin-bottom: 25px;
        }

        .job-header {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 8px;
            flex-wrap: wrap;
        }

        .job-title {
            font-weight: bold;
            font-size: 0.95rem;
        }

        .job-date {
            font-size: 0.9rem;
            color: #666;
            font-weight: normal;
        }

        .job-achievements {
            list-style: none;
            padding-left: 0;
        }

        .job-achievements li {
            position: relative;
            padding-left: 20px;
            margin-bottom: 5px;
            font-size: 0.9rem;
            line-height: 1.5;
        }

        .job-achievements li::before {
            content: "•";
            position: absolute;
            left: 0;
            color: #8B5A96;
            font-weight: bold;
        }

        .education-item {
            margin-bottom: 20px;
        }

        .education-header {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 5px;
            flex-wrap: wrap;
        }

        .degree {
            font-weight: bold;
            font-size: 0.95rem;
        }

        .education-date {
            font-size: 0.9rem;
            color: #666;
        }

        .institution {
            font-size: 0.9rem;
            color: #666;
            margin-bottom: 5px;
        }

        .education-details {
            list-style: none;
            padding-left: 0;
        }

        .education-details li {
            position: relative;
            padding-left: 20px;
            margin-bottom: 3px;
            font-size: 0.85rem;
            line-height: 1.4;
        }

        .education-details li::before {
            content: "•";
            position: absolute;
            left: 0;
            color: #8B5A96;
            font-weight: bold;
        }

        .additional-info {
            list-style: none;
            padding-left: 0;
        }

        .additional-info li {
            position: relative;
            padding-left: 20px;
            margin-bottom: 8px;
            font-size: 0.9rem;
            line-height: 1.5;
        }

        .additional-info li::before {
            content: "•";
            position: absolute;
            left: 0;
            color: #8B5A96;
            font-weight: bold;
        }

        .info-category {
            font-weight: bold;
        }

        @media (max-width: 600px) {
            .name {
                font-size: 2rem;
            }
            
            .job-header,
            .education-header {
                flex-direction: column;
                align-items: flex-start;
            }
            
            .job-date,
            .education-date {
                margin-top: 2px;
            }
        }  </style>
</head>
<body>
    
  <div class="header">
    <h1 class="name">{{ name | upper }}</h1>
    <div class="contact-info">{{ address }} • {{ phone }} • {{ email }}</div>
    <div class="contact-info">{{ website }}</div>
  </div>

  <div class="divider"></div>

  <div class="section">
    <h2 class="section-title">Summary</h2>
    <p class="summary-text">
      {{ summary }}
    </p>
  </div>

  <div class="section">
    <h2 class="section-title">Work Experience</h2>
    {% for job in work_experience %}
    <div class="job">
      <div class="job-header">
        <div class="job-title">{{ job.title }}, {{ job.company }}</div>
        <div class="job-date">{{ job.dates }}</div>
      </div>
      <ul class="job-achievements">
        {% for achievement in job.achievements %}
        <li>{{ achievement }}</li>
        {% endfor %}
      </ul>
    </div>
    {% endfor %}
  </div>

  <div class="section">
    <h2 class="section-title">Projects</h2>
    {% for project in projects %}
    <div class="job">
      <div class="job-header">
        <div class="job-title">{{ project.title }}</div>
        <div class="job-date">{{ project.year }}</div>
      </div>
      <ul class="job-achievements">
        {% for detail in project.details %}
        <li>{{ detail }}</li>
        {% endfor %}
      </ul>
    </div>
    {% endfor %}
  </div>

  <div class="section">
    <h2 class="section-title">Education</h2>
    {% for edu in education %}
    <div class="education-item">
      <div class="education-header">
        <div class="degree">{{ edu.degree }}</div>
        <div class="education-date">{{ edu.dates }}</div>
      </div>
      <div class="institution">{{ edu.institution }}</div>
      <ul class="education-details">
        {% for detail in edu.details %}
        <li>{{ detail }}</li>
        {% endfor %}
      </ul>
    </div>
    {% endfor %}
  </div>


<form method="POST" action="/download">
  <button type="submit">Download as Word (DOCX)</button>
</form>
</body>
</html>

        
        """
        # Render the HTML with your data
        rendered_html = render_template_string(html_template, **resume_data)
        
        # PDF options for better quality
        options = {
            'page-size': 'A4',
            'margin-top': '0.75in',
            'margin-right': '0.75in',
            'margin-bottom': '0.75in',
            'margin-left': '0.75in',
            'encoding': "UTF-8",
            'no-outline': None,
            'enable-local-file-access': None
        }
        import os
        
        # Your specific wkhtmltopdf path
        wkhtmltopdf_path = r"D:\wkhtmltopdf\bin\wkhtmltopdf.exe"
        
        if os.path.exists(wkhtmltopdf_path):
            config = pdfkit.configuration(wkhtmltopdf=wkhtmltopdf_path)
        else:
              # Fallback - try without configuration
            print('nto foudn')
            config = pdfkit.configuration()
          
        # Generate PDF
        output_path = os.path.join("generated", "resume.pdf")
        os.makedirs("generated", exist_ok=True)
        pdfkit.from_string(rendered_html, output_path, options=options, configuration=config)

        return send_file(output_path, as_attachment=True)
                
    except Exception as e:
        return f"Error generating PDF: {str(e)}"


if __name__ == "__main__":
    app.run(debug=True)