import "@fontsource-variable/instrument-sans";
import "@fontsource-variable/literata";
import "@fontsource-variable/literata/wght-italic.css";
import "./styles.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { App } from "./App";

// This kind of router lets the editor hold a navigation back while work is unsaved.
const router = createBrowserRouter([{ path: "*", element: <App /> }]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
