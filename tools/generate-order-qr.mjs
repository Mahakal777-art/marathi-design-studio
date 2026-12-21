import { writeFile } from "node:fs/promises";
import qrcode from "../worker/src/qrcode.mjs";
import { ORDER_CONFIG, orderUpiUri } from "../js/order-config.mjs";

export function generateOrderQrSvg() {
  const code = qrcode(0, "M");
  code.addData(orderUpiUri(), "Byte");
  code.make();
  return code.createSvgTag({
    cellSize: 5,
    margin: 20,
    alt: "UPI payment QR for " + ORDER_CONFIG.payeeName,
    title: "Marathi Design Studio order payments"
  });
}

if (process.argv[1] && process.argv[1].replaceAll("\\", "/").endsWith("tools/generate-order-qr.mjs")) {
  await writeFile("assets/order-upi-qr.svg", generateOrderQrSvg(), "utf8");
  console.log("Generated assets/order-upi-qr.svg");
}
