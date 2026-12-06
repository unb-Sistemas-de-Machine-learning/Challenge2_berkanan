const MAX_IMAGE_SIDE = 1280
const MAX_IMAGE_BYTES = 300 * 1024
const JPEG_QUALITIES = [0.85, 0.75, 0.65, 0.55, 0.45, 0.4]

function readBlobAsBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error("Não foi possível ler a imagem."))
    reader.onabort = () => reject(new Error("Não foi possível ler a imagem."))
    reader.onload = () => {
      if (typeof reader.result !== "string") {
        reject(new Error("Não foi possível ler a imagem."))
        return
      }

      const separator = reader.result.indexOf(",")
      if (separator < 0) {
        reject(new Error("Não foi possível ler a imagem."))
        return
      }

      resolve(reader.result.slice(separator + 1))
    }
    reader.readAsDataURL(blob)
  })
}

function canvasToJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob) resolve(blob)
        else reject(new Error("Não foi possível comprimir a imagem."))
      },
      "image/jpeg",
      quality,
    )
  })
}

export async function compressImage(file: File): Promise<string> {
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file)
  } catch {
    throw new Error("Não foi possível ler a imagem. Selecione outra foto.")
  }

  try {
    if (typeof document === "undefined") {
      throw new Error("O canvas não está disponível neste navegador.")
    }

    const canvas = document.createElement("canvas")
    const context = canvas.getContext("2d")
    if (!context || typeof canvas.toBlob !== "function") {
      throw new Error("O canvas não está disponível neste navegador.")
    }

    const scale = Math.min(1, MAX_IMAGE_SIDE / Math.max(bitmap.width, bitmap.height))
    canvas.width = Math.max(1, Math.round(bitmap.width * scale))
    canvas.height = Math.max(1, Math.round(bitmap.height * scale))
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)

    for (const quality of JPEG_QUALITIES) {
      const blob = await canvasToJpeg(canvas, quality)
      if (blob.size <= MAX_IMAGE_BYTES) return await readBlobAsBase64(blob)
    }

    throw new Error("Não foi possível reduzir a imagem para no máximo 300 KB.")
  } finally {
    bitmap.close()
  }
}
