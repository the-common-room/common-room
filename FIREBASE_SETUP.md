# Turning on accounts and sync

You do this **once**. Everyone who uses the app then makes their own account inside it.

## 1. Make the project
1. Go to **console.firebase.google.com** and sign in with Google.
2. Create a project, for example `common-room`. You can turn Google Analytics off.
3. Stay on the free **Spark** plan. It doesn't need a card.

## 2. Turn on email sign-in
1. Open **Authentication** and press **Get started**.
2. Under **Sign-in method**, choose **Email/Password**, turn on the first switch and save.

## 3. Create the database
1. Open **Firestore Database** and press **Create database**.
2. Keep the database ID as `(default)`. Pick a location near you. It can't be changed later.
3. Choose **production mode**.
4. Open the **Rules** tab, replace everything with the contents of [`firestore.rules`](firestore.rules), and press **Publish**. This is what keeps each person's work private, so don't skip it.

## 4. Get the two values
1. Open **Project settings** (the gear), and under **Your apps** add a **Web app** (`</>`). You don't need Firebase Hosting.
2. Copy `projectId` and `apiKey` from the code it shows into `build/firebase.json`.

Both values are meant to be visible inside apps. Never share a **service account** key or a password.

## 5. Rebuild
```bash
python3 build/build.py
```
```bash
python3 build/build_android.py
```
While `build/firebase.json` is empty, accounts stay switched off and the app works as before.

## Good to know
- As the project owner, you can see what people store in the Firebase console. Treat it as private, and tell people so (the Sync page does).
- People can delete their account and online data from the Sync page.
- Uploaded files and pictures don't sync yet.
