// server/index.js
require("dotenv").config();
const express = require("express");
const bodyParser = require("body-parser");
const path = require("path");
const { OpenAI } = require("openai");

const app = express();
app.use(bodyParser.json());

// Allow static files (HTML/JS/CSS) to be served
app.use(express.static(path.join(__dirname, "../")));

const openai = new OpenAI({
  apiKey: process.env.OPENAI_API_KEY
});

// CUSTOM WEBSITE CONTEXT — very important
const WEBSITE_CONTEXT = `
This website is a financial planning and investment simulation platform.
It includes:
- Dashboard with investment KPIs
- Monte Carlo simulation for portfolio outcomes
- Stress testing for equity and gold portfolios
- SIP planner
- Asset allocation tools
- User login/signup
- Multiple HTML pages like home, dashboard, contact, login, signup

Help users by explaining these features clearly when asked.
`;

// Chat API
app.post("/api/chat", async (req, res) => {
  try {
    const message = req.body.message || "";

    const completion = await openai.chat.completions.create({
      model: "gpt-4o-mini",
      messages: [
        { role: "system", content: "You are a helpful assistant for a financial planning website." },
        { role: "system", content: WEBSITE_CONTEXT },
        { role: "user", content: message }
      ]
    });

    const answer = completion.choices[0].message.content;

    res.send({ status: "ok", answer });
  } catch (err) {
    console.error(err);
    res.status(500).send({ status: "err", message: "Server error" });
  }
});

// Start server
app.listen(process.env.PORT, () => {
  console.log("Chatbot running on port", process.env.PORT);
});
