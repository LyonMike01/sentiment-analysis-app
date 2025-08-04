document.addEventListener('DOMContentLoaded', function() {
    const textInput = document.getElementById('text-input');
    const textForm = document.getElementById('text-form');
    const resultDiv = document.getElementById('real-time-result');

    if (textInput && textForm) {
        const socket = io();

        // Grammar checking regex patterns
        const grammarRules = [
            { pattern: /\bi\b/g, replacement: '<span class="underline text-red-600">i</span>', message: 'Capitalize "I"' },
            { pattern: /^[a-z]/, replacement: (match) => `<span class="underline text-red-600">${match}</span>`, message: 'Capitalize the first letter of a sentence' },
            { pattern: /\s\s+/g, replacement: '<span class="underline text-red-600">  </span>', message: 'Avoid multiple spaces' },
            { pattern: /\b(he|she|it)\s+(are|were)\b/gi, replacement: (match) => `<span class="underline text-red-600">${match}</span>`, message: 'Subject-verb agreement error (e.g., "he are" should be "he is")' }
        ];

        // Function to check and highlight grammar errors
        function checkGrammar() {
            let text = textInput.innerHTML.replace(/<[^>]+>/g, ''); // Strip existing HTML tags
            let cleanText = text; // Store clean text for sentiment analysis
            let highlightedText = text;

            // Apply grammar rules
            grammarRules.forEach(rule => {
                if (typeof rule.replacement === 'function') {
                    highlightedText = highlightedText.replace(rule.pattern, rule.replacement);
                } else {
                    highlightedText = highlightedText.replace(rule.pattern, rule.replacement);
                }
            });

            // Update contenteditable div only if highlighting changed
            if (highlightedText !== textInput.innerHTML) {
                textInput.innerHTML = highlightedText;
                // Restore cursor position
                const range = document.createRange();
                const sel = window.getSelection();
                range.selectNodeContents(textInput);
                range.collapse(false);
                sel.removeAllRanges();
                sel.addRange(range);
            }

            return cleanText;
        }

        // Check grammar on input
        textInput.addEventListener('input', function() {
            checkGrammar();
        });

        // Handle form submission for sentiment analysis
        textForm.addEventListener('submit', function(event) {
            event.preventDefault();
            const text = checkGrammar(); // Get clean text without HTML tags
            if (text) {
                socket.emit('analyze_text', { text: text });
                resultDiv.classList.remove('hidden');
            } else {
                resultDiv.classList.add('hidden');
                alert('Please enter text to analyze.');
            }
        });

        // Handle real-time results
        socket.on('sentiment_result', function(data) {
            if (data.error) {
                resultDiv.classList.add('hidden');
                alert(data.error);
                return;
            }
            resultDiv.classList.remove('hidden');
            document.getElementById('rt-text').textContent = data.text;
            document.getElementById('rt-sentiment').textContent = data.sentiment;
            document.getElementById('rt-score').textContent = (data.score * 100).toFixed(2);
            document.getElementById('rt-vader').textContent = (data.vader_compound * 100).toFixed(2);

            // Apply sentiment-based styling
            resultDiv.className = 'mt-4 p-4 rounded-lg shadow-md';
            if (data.sentiment === 'Positive') {
                resultDiv.classList.add('bg-green-100', 'text-green-800');
            } else if (data.sentiment === 'Negative') {
                resultDiv.classList.add('bg-red-100', 'text-red-800');
            } else {
                resultDiv.classList.add('bg-blue-100', 'text-blue-800');
            }
        });
    } else {
        console.warn('text-input or text-form element not found; skipping event listener setup.');
    }

    // Handle file upload feedback
    const uploadForm = document.getElementById('upload-form');
    const fileInput = document.getElementById('file-input');
    const loadingIndicator = document.getElementById('loading-indicator');

    if (uploadForm && fileInput) {
        fileInput.addEventListener('change', function() {
            console.log('File selected:', this.files[0]?.name || 'None');
        });

        uploadForm.addEventListener('submit', function(event) {
            console.log('Upload form submitting');
            console.log('Selected file:', fileInput.files[0]?.name || 'None');
            if (!fileInput.files.length) {
                event.preventDefault();
                alert('Please select a file before uploading.');
                return;
            }
            const fileSize = fileInput.files[0].size;
            if (fileSize > 10 * 1024 * 1024) {
                event.preventDefault();
                alert('File size exceeds 10MB limit.');
                return;
            }
            loadingIndicator.classList.remove('hidden');
        });
    } else {
        console.warn('upload-form or file-input not found; skipping upload event setup.');
    }
});