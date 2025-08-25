
from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import requests
from dotenv import load_dotenv
from flask import render_template
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader, TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter
from werkzeug.utils import secure_filename
from langchain.schema import Document
from pptx import Presentation
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

class PPTXLoader:
    def __init__(self, file_path):
        self.file_path = file_path

    def load(self):
        prs = Presentation(self.file_path)
        full_text = []

        for slide in prs.slides:
            slide_text = []
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    slide_text.append(shape.text)
            full_text.append("\n".join(slide_text))

        joined_text = "\n\n".join(full_text)
        return [Document(page_content=joined_text)]


 
# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

app = Flask(__name__)
CORS(app)


llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=GEMINI_API_KEY)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

embedding_model = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
def load_and_embed(file_path):
    # 1. Load based on file type
    if file_path.endswith(".pdf"):
        loader = PyPDFLoader(file_path)
    elif file_path.endswith(".docx"):
        loader = Docx2txtLoader(file_path)
    elif file_path.endswith(".txt"):
        loader = TextLoader(file_path)
    elif file_path.endswith(".pptx"):
         loader = PPTXLoader(file_path)
    else:
        raise ValueError("Unsupported file format")

    # 2. Load and split document
    documents = loader.load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    docs = splitter.split_documents(documents)

    faiss_path = "faiss_index"

    # 3. Load existing index if available, else create new
    if os.path.exists(faiss_path):
        vectorstore = FAISS.load_local(
            faiss_path,
            embedding_model,
            allow_dangerous_deserialization=True
        )
        vectorstore.add_documents(docs)
    else:
        vectorstore = FAISS.from_documents(docs, embedding_model)

    # 4. Save updated index
    vectorstore.save_local(faiss_path)

    return vectorstore

# ==========================
# Routes
# ==========================
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/quiz')
def quiz_page():
    return render_template('quiz.html')

@app.route('/prompt')
def settings_page():
    return render_template('prompt.html')

@app.route('/quizzes')
def quizzes_page():
    return render_template('history.html')



@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    
    try:
        # Clear existing FAISS index if it exists
        faiss_path = "faiss_index"
        if os.path.exists(faiss_path):
            import shutil
            shutil.rmtree(faiss_path)
            
        file.save(filepath)
        load_and_embed(filepath)
        return jsonify({'message': 'File uploaded and processed successfully'}), 200
    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': str(e)}), 500



@app.route('/generate-quiz', methods=['POST'])
def generate_quiz():
    try:
        data = request.get_json()
        difficulty = data.get("difficulty", "Medium")
        question_type = data.get("questionType", "Multiple Choice")
        question_count = int(data.get("questionCount", 5))
        topic = data.get("topic", "")

        # Load FAISS vectorstore
        vectorstore = FAISS.load_local(
            "faiss_index",
            embedding_model,
            allow_dangerous_deserialization=True
        )
        
        
        # Use topic as query if provided, otherwise general query
        query = topic if topic else "Generate a relevant quiz from this document"
        docs = vectorstore.similarity_search(query, k=5)

        if not docs:
            return jsonify({"error": "No relevant content found in document."}), 400

        content = "\n".join([doc.page_content for doc in docs])
        if not content.strip():
            return jsonify({"error": "Empty content fetched from document."}), 400

        # Define prompt template
        prompt_template = PromptTemplate(
            input_variables=["content", "difficulty", "question_type", "question_count"],
            template="""
            Based on the following content, generate a {difficulty} level quiz with {question_count} {question_type} questions.
            Format each question clearly with the correct answer marked.
            
            For multiple choice questions:
             Question text?
            a) Option 1
            b) Option 2
            c) Option 3
            d) Option 4
            Answer: [correct option]
            Explanation: [brief explanation if available]
            
            For true/false questions:
             Statement?
            a) True
            b) False
            Answer: [True/False]
            Explanation: [brief explanation if available]
            
            For fill in the blank questions:
             Statement with _____ to fill.
            Answer: [correct answer]
            Explanation: [brief explanation if available]
            
            Content to base quiz on:
            {content}
            """
        )

        # Create LLM chain
        quiz_chain = LLMChain(
            llm=llm,
            prompt=prompt_template,
            verbose=True
        )

        # Run the chain
        result = quiz_chain.run({
            "content": content,
            "difficulty": difficulty,
            "question_type": question_type,
            "question_count": question_count
        })

        return jsonify({
            "quiz": result,
            "meta": {
                "difficulty": difficulty,
                "questionType": question_type,
                "questionCount": question_count,
                "source": "document"
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500
  

@app.route('/generate-custom-quiz', methods=['POST'])
def generate_topic_quiz():
    data = request.get_json()
    topic = data.get("topic")
    difficulty = data.get("difficulty", "Medium")
    question_type = data.get("question_type", "Multiple Choice")  
    question_count = int(data.get("count", 5))
    print(question_type)

    # Define format instructions based on question type
    if question_type.lower() == "multiple choice":
        format_example = """
FORMAT EXAMPLE:
Question text?
a) Option 1  
b) Option 2  
c) Option 3  
d) Option 4  
Answer: a  
Explanation: [brief explanation if available]
"""
    elif question_type.lower() == "true/false":
        format_example = """
FORMAT EXAMPLE:
Question text?
a) True  
b) False  
Answer: a  
Explanation: [brief explanation if available]
"""
    elif question_type.lower() == "fill in the blanks":
        format_example = """
FORMAT EXAMPLE:
Fill in the blank: [question with blank]  
Answer: [correct word or phrase]  
Explanation: [brief explanation if available]
"""
    else:
        format_example = ""

    # Final prompt assembly
    prompt = f"""
You are a quiz generation assistant. Generate a quiz based on the topic: "{topic}".

Generate exactly {question_count} {question_type.lower()} questions at a {difficulty.lower()} difficulty level.

IMPORTANT INSTRUCTIONS:
1. Generate EXACTLY {question_count} questions - no more, no less.
2. Follow the specified format strictly.
3. Ensure all questions are relevant to the topic: "{topic}".
4. Make all questions {question_type.lower()} type.
5. Ensure questions are appropriate for {difficulty} difficulty level.
6. Ensure questions are appropriate for {question_type} question type.

{format_example}

NOW GENERATE EXACTLY {question_count} QUESTIONS IN THE SPECIFIED FORMAT:
"""

    headers = {
        "Content-Type": "application/json",
        "X-goog-api-key": GEMINI_API_KEY
    }
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 2000,
            "temperature": 0.7
        }
    }

    response = requests.post(GEMINI_API_URL, headers=headers, json=payload)
    result = response.json()
    print(result)
    output_text = result["candidates"][0]["content"]["parts"][0]["text"]

    return jsonify({
        "quiz": output_text,
        "meta": {
            "difficulty": difficulty,
            "questionType": question_type,
            "questionCount": question_count,
        }
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)