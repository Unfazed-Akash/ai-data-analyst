document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const chatMessages = document.getElementById('chat-messages');
    const messageForm = document.getElementById('message-form');
    const userInput = document.getElementById('user-input');
    const sendButton = document.getElementById('send-button');
    const uploadButton = document.getElementById('upload-button');
    const csvUploadInput = document.getElementById('csv-upload');
    const toastContainer = document.getElementById('toast-container');

    // --- HELPER FUNCTIONS ---
    const scrollToBottom = () => {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    };

    const showToast = (message, type = 'success') => {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.remove();
        }, 5000); // Remove after 5 seconds
    };

    const addMessage = (content, sender) => {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.innerHTML = content;
        messageDiv.appendChild(contentDiv);
        chatMessages.appendChild(messageDiv);
        scrollToBottom();
        return messageDiv;
    };
    
    const setInputDisabled = (disabled) => {
        userInput.disabled = disabled;
        sendButton.disabled = disabled;
    };

    // --- INITIAL STATE ---
    addMessage("Hello! Please upload a CSV file to begin your analysis.", "bot");

    // --- EVENT LISTENERS ---
    uploadButton.addEventListener('click', () => csvUploadInput.click());

    csvUploadInput.addEventListener('change', async (event) => {
        const file = event.target.files[0];
        if (!file) return;

        const uploadMessage = addMessage("Uploading and processing your file...", "bot");
        const formData = new FormData();
        formData.append('csvFile', file);

        try {
            const response = await fetch('/upload', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok && data.status === 'success') {
                uploadMessage.remove(); // Remove "Uploading..." message
                addMessage(`Successfully loaded <strong>${data.filename}</strong> (${data.shape[0]} rows, ${data.shape[1]} columns). You can now ask anything about the data.`, "bot");
                showToast(`File loaded: ${data.filename}`, 'success');
                setInputDisabled(false);
                userInput.focus();
            } else {
                throw new Error(data.message || 'Failed to upload file.');
            }
        } catch (error) {
            uploadMessage.remove();
            addMessage(`Error: ${error.message}`, 'bot');
            showToast(error.message, 'error');
            console.error('Upload failed:', error);
        } finally {
            csvUploadInput.value = '';
        }
    });

    messageForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        const query = userInput.value.trim();
        if (!query) return;

        addMessage(query, 'user');
        userInput.value = '';
        setInputDisabled(true);

        const typingIndicator = addMessage(
            '<div class="typing-indicator"><span></span><span></span><span></span></div>',
            'bot'
        );

        try {
            const response = await fetch('/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query }),
            });
            const data = await response.json();
            
            typingIndicator.querySelector('.message-content').textContent = data.response || 'Sorry, I could not process that.';
        } catch (error) {
            typingIndicator.querySelector('.message-content').textContent = 'An error occurred. Please check the console and try again.';
            console.error('Analysis failed:', error);
        } finally {
            setInputDisabled(false);
            userInput.focus();
            scrollToBottom();
        }
    });
});