'use strict';

import { initializeApp } from "https://www.gstatic.com/firebasejs/9.22.2/firebase-app.js";
import { getAuth, createUserWithEmailAndPassword, signInWithEmailAndPassword, signOut } from "https://www.gstatic.com/firebasejs/9.22.2/firebase-auth.js";
import { API_KEY, APP_ID, AUTH_DOMAIN, MESSAGING_SENDER_ID, PROJECT_ID, STORAGE_BUCKET } from './constants.js'

const firebaseConfig = {
    apiKey: API_KEY,
    authDomain: AUTH_DOMAIN,
    projectId: PROJECT_ID,
    storageBucket: STORAGE_BUCKET,
    messagingSenderId: MESSAGING_SENDER_ID,
    appId: APP_ID
};

window.addEventListener("load", function () {
    const app = initializeApp(firebaseConfig);
    const auth = getAuth(app);
    const signUp = document.getElementById("sign-up");
    !!signUp && signUp.addEventListener("click", function () {
        const email = document.getElementById("email").value;
        const password = document.getElementById("password").value;
        if(!email.trim() || !password.trim()) {
            return window.alert("please enter email and password")
        }
        createUserWithEmailAndPassword(auth, email, password)
            .then((userCredential) => {
                const user = userCredential.user;
                user.getIdToken().then((token) => {
                    window.alert("account ceate success!")
                    document.cookie = "token=" + token + ";path=/;SameSite=Strict";
                    window.location = "/";
                });
            })
            .catch((error) => {
                console.log(error.code + error.message);
                window.alert("Error, please try later")
            });
    });

    const login = document.getElementById("login");
    !!login && login.addEventListener('click', function () {
        const email = document.getElementById("email").value;
        const password = document.getElementById("password").value;
        if(!email.trim() || !password.trim()) {
            return window.alert("please enter email and password")
        }
        signInWithEmailAndPassword(auth, email, password)
            .then((userCredential) => {
                const user = userCredential.user;
                console.log("logged in");

                user.getIdToken().then((token) => {
                    document.cookie = "token=" + token + ";path=/;SameSite=Strict";
                    console.log(window.location.pathname)
                    if(window.location.pathname == '/') {
                        window.location.reload();
                    } else {
                        window.location = "/";
                    }
                });
            })
            .catch((error) => {
                console.log(error.code + error.message);
                if(error.code == "auth/invalid-login-credentials") {
                    window.alert("Wrong email or password")
                } else {
                    window.alert("Error, please try later")
                }
            });
    });
});