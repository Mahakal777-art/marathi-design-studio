import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

const PACKAGE = "pdf-lib@1.17.1";
const EXPECTED_SHA512 = "V/mpyJAoTsN4cnP31vc0wfNA1+p20evqqnap0KLoRUN0Yk/p3wN52DOEsL4oBFcLdb76hlpKPtzJIgo67j/XLw==";

export async function vendorPdfLib(destination) {
  const temporary = await mkdtemp(join(tmpdir(), "mds-pdf-lib-"));
  try {
    const npmArguments = ["pack", PACKAGE, "--ignore-scripts", "--json", "--pack-destination", temporary];
    const packed = process.env.npm_execpath
      ? execFileSync(process.execPath, [process.env.npm_execpath, ...npmArguments], {
          encoding: "utf8", stdio: ["ignore", "pipe", "pipe"],
        })
      : execFileSync(process.platform === "win32" ? "npm.cmd" : "npm", npmArguments, {
          encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], shell: process.platform === "win32",
        });
    const result = JSON.parse(packed)[0];
    if (!result || result.version !== "1.17.1" || !result.filename) {
      throw new Error("Pinned pdf-lib package metadata did not match version 1.17.1.");
    }
    const tarball = join(temporary, result.filename);
    const bytes = await readFile(tarball);
    const integrity = createHash("sha512").update(bytes).digest("base64");
    if (integrity !== EXPECTED_SHA512) {
      throw new Error("Pinned pdf-lib package integrity check failed.");
    }
    const library = execFileSync("tar", ["-xOf", tarball, "package/dist/pdf-lib.min.js"], {
      maxBuffer: 4 * 1024 * 1024,
    });
    const license = execFileSync("tar", ["-xOf", tarball, "package/LICENSE.md"], {
      maxBuffer: 32 * 1024,
    });
    if (library.length < 100000 || !library.includes(Buffer.from("PDFDocument"))) {
      throw new Error("The pinned pdf-lib browser distribution is missing or unexpectedly small.");
    }
    const assetSha256 = createHash("sha256").update(library).digest("hex");
    console.log("Verified pinned pdf-lib browser asset SHA-256: " + assetSha256);
    await mkdir(destination, { recursive: true });
    await writeFile(join(destination, "pdf-lib.min.js"), library);
    await writeFile(join(destination, "PDF-LIB-LICENSE.md"), license);
    return { package: PACKAGE, integrity: "sha512-" + integrity, assetSha256, bytes: library.length };
  } finally {
    await rm(temporary, { recursive: true, force: true });
  }
}