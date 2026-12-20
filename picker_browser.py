"""Exercise the browser file picker boundary without touching the real filesystem."""
import base64


def pick_file(page, button, name):
    downloads = []
    listener = downloads.append
    page.on("download", listener)
    page.evaluate("""() => {
        window.picked = []
        window.saved = null
        window.aborted = false
        window.showSaveFilePicker = async ({suggestedName}) => {
            picked.push(suggestedName)
            if (picked.length === 1) throw new DOMException("Cancelled", "AbortError")
            let bytes
            return {createWritable: async () => ({
                async abort() { window.aborted = true },
                async write(blob) {
                    if (picked.length === 2) throw new Error("Disk full")
                    bytes = await new Response(blob).bytes()
                },
                async close() { window.saved = bytes.toBase64() }
            })}
        }
    }""")
    button.click()
    assert page.evaluate("picked") == [name]
    assert page.evaluate("saved") is None
    button.click()
    page.wait_for_function("aborted", timeout=2000)
    assert page.evaluate("saved") is None
    button.click()
    page.wait_for_function("saved !== null", timeout=5000)
    assert page.evaluate("picked") == [name, name, name]
    assert not downloads
    page.remove_listener("download", listener)
    page.evaluate("window.showSaveFilePicker = undefined")
    return base64.b64decode(page.evaluate("saved"))
