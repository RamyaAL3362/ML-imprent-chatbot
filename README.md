# FAQ Assistant

This project now includes a FastAPI backend with Sentence-BERT embeddings and FAISS retrieval.

## Features

- FastAPI backend in [backend/main.py](C:\Users\ramya\OneDrive\Documents\Pictures\Desktop\ml_end\backend\main.py)
- Sentence-BERT embeddings in [backend/retriever.py](C:\Users\ramya\OneDrive\Documents\Pictures\Desktop\ml_end\backend\retriever.py)
- FAISS vector similarity index
- TF-IDF lexical scoring combined with semantic similarity
- Frontend UI with category browsing, search, voice input, and JSON upload

## Run

Start the backend from the project root:

```powershell
uvicorn backend.main:app --reload
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Replace the sample FAQ document

Update the backend FAQ source in [faq_data.json](C:\Users\ramya\OneDrive\Documents\Pictures\Desktop\ml_end\backend\faq_data.json) with content shaped like this:

```json
{
  "HR": [
    {
      "question": "What is the leave policy?",
      "answer": "Employees receive 18 paid leave days per year."
    }
  ],
  "IT": [
    {
      "question": "How do I reset my password?",
      "answer": "Use the password reset portal."
    }
  ]
}
```

- Or a DOCX file with content formatted like:

## Notes

- Voice input works in browsers that support `SpeechRecognition` or `webkitSpeechRecognition`.
- Backend FAQ data lives in [faq_data.json](C:\Users\ramya\OneDrive\Documents\Pictures\Desktop\ml_end\backend\faq_data.json).
- The sample template is also available at [sample-faq.json](C:\Users\ramya\OneDrive\Documents\Pictures\Desktop\ml_end\sample-faq.json).
