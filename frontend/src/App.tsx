import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { AppShell } from "@/components/layout/AppShell"
import Comparar from "@/pages/Comparar"
import Duvida from "@/pages/Duvida"
import Home from "@/pages/Home"
import Rotulo from "@/pages/Rotulo"

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<Home />} />
          <Route path="/rotulo" element={<Rotulo />} />
          <Route path="/comparar" element={<Comparar />} />
          <Route path="/duvida" element={<Duvida />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

