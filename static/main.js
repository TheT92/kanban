'use strict';

import { initializeApp } from "https://www.gstatic.com/firebasejs/9.22.2/firebase-app.js";
import { getAuth, signOut } from "https://www.gstatic.com/firebasejs/9.22.2/firebase-auth.js";
import { API_KEY, APP_ID, AUTH_DOMAIN, MESSAGING_SENDER_ID, PROJECT_ID, STORAGE_BUCKET } from './constants.js'

const firebaseConfig = {
    apiKey: API_KEY,
    authDomain: AUTH_DOMAIN,
    projectId: PROJECT_ID,
    storageBucket: STORAGE_BUCKET,
    messagingSenderId: MESSAGING_SENDER_ID,
    appId: APP_ID
};

window.handleLogout = function () {
    const app = initializeApp(firebaseConfig);
    const auth = getAuth(app);
    signOut(auth)
        .then((output) => {
            // remove the ID token for the user and force a redirect to /
            alert("You have signed out")
            document.cookie = "token=;path=/;SameSite=Strict";
            window.location = "/";
        });
}