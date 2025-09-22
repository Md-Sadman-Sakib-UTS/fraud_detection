# FraudWatch Frontend

This directory is reserved for the Vite + React TypeScript single-page application that surfaces model predictions.

To scaffold the project once Node.js tooling is ready:

```bash
npm create vite@latest ./ -- --template react-ts
npm install
npm run dev
```

Set the `VITE_API_URL` environment variable to the API Gateway endpoint that fronts the predict proxy Lambda.
