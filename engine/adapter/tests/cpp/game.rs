//! Builds the library and the program in C++, and talks to the program.

use std::env;
use std::env::consts::{ARCH, DLL_SUFFIX};
use std::error::Error;
use std::fs;
use std::io::{BufRead as _, BufReader, Write as _};
use std::path::{Path, PathBuf};
use std::process::{self, Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::LazyLock;

use serde_json::Value;

use crate::Tested;
use crate::folder::Folder;

pub(crate) const PACKAGE: &str = env!("CARGO_MANIFEST_DIR");

type Built<Thing> = LazyLock<Result<Thing, String>>;

/// The library as a game gets it.
static FINISHED: Built<Library> = LazyLock::new(|| Library::build(&["--release"]));
/// The library that can panic on purpose.
static FOR_TESTS: Built<Library> =
    LazyLock::new(|| Library::build(&["--features", "panics-for-tests"]));
/// The program is the same for both, because both have the same functions.
static PROGRAM: Built<PathBuf> =
    LazyLock::new(|| build_program(finished()?).map_err(|error| error.to_string()));

/// The file that a game loads: a `.so` on Linux, and a `.dll` on Windows.
pub(crate) struct Library(PathBuf);

impl Library {
    /// Ask Cargo to build it. Only Cargo knows where the file is, so it says that in JSON. What the compiler
    /// complains about does not come in JSON, and goes straight to whoever runs the tests.
    fn build(how: &[&str]) -> Result<Self, String> {
        let mut cargo = Command::new(env!("CARGO"));
        cargo.args(["build", "--quiet", "--locked"]);
        cargo.args(["--message-format=json-render-diagnostics"]);
        cargo.args(["--package", "xpired-adapter"]).args(how);
        let done = cargo.current_dir(PACKAGE).stderr(Stdio::inherit()).output();
        let done = done.map_err(|error| error.to_string())?;
        let messages = String::from_utf8_lossy(&done.stdout);
        let mut messages = messages.lines().map(serde_json::from_str::<Value>);
        let built = messages.find_map(|message| {
            let message = message.ok()?;
            let is_it = message["reason"] == "compiler-artifact"
                && message["target"]["name"] == "xpired_adapter";
            let files = message["filenames"].as_array().filter(|_| is_it)?;
            let mut files = files.iter().filter_map(Value::as_str);
            let file = files.find(|file| file.ends_with(DLL_SUFFIX))?;
            Some(Self(file.into()))
        });
        let built = built.filter(|_| done.status.success());
        built.ok_or_else(|| "Cargo made no library. It has said above why.".to_owned())
    }

    pub(crate) fn file(&self) -> &Path {
        &self.0
    }

    /// Return a file that belongs to it. On Windows, there are two: with the end `dll.lib`, what a compiler
    /// needs to use it, and with the end `pdb`, the lines of the code.
    pub(crate) fn beside(&self, end: &str) -> PathBuf {
        self.0.with_extension(end)
    }

    /// Start the program with this library. It finds the library because its folder comes first in the list
    /// of folders where the system looks.
    pub(crate) fn command(&self, what: &str, folder: &Folder) -> Result<Command, Box<dyn Error>> {
        let list = if cfg!(windows) {
            "PATH"
        } else {
            "LD_LIBRARY_PATH"
        };
        let others = env::var_os(list).unwrap_or_default();
        let first = self.0.parent().map(Path::to_path_buf);
        let folders = first.into_iter().chain(env::split_paths(&others));
        let mut command = Command::new(PROGRAM.as_ref().map_err(Clone::clone)?);
        command.env(list, env::join_paths(folders)?);
        command.arg(what).arg(folder.path());
        Ok(command)
    }

    /// Start the program, let `work` ask it whatever it wants, and end it. It MUST end without a complaint,
    /// which is where `AddressSanitizer` would say what is wrong with the memory.
    pub(crate) fn play<Work>(&self, folder: &Folder, work: Work) -> Tested
    where
        Work: FnOnce(&mut Game) -> Tested,
    {
        Self::talk(self.command("talk", folder)?, work)
    }

    /// The same as `play`, but no file that the program writes can get larger than about 100 KB. A write
    /// beyond that fails, as on a full disk.
    ///
    /// The shell sets the limit, and the program keeps it. Some shells count in pieces of 512 bytes, and others
    /// in 1,024. At the limit, a signal would end the program, so the shell turns that off too.
    #[cfg(target_os = "linux")]
    pub(crate) fn play_with_small_files<Work>(&self, folder: &Folder, work: Work) -> Tested
    where
        Work: FnOnce(&mut Game) -> Tested,
    {
        let game = self.command("talk", folder)?;
        let mut shell = Command::new("sh");
        shell.args(["-c", "trap '' XFSZ; ulimit -f 128; exec \"$0\" \"$@\""]);
        shell.arg(game.get_program()).args(game.get_args());
        for (name, value) in game.get_envs() {
            shell.env(name, value.unwrap_or_default());
        }
        Self::talk(shell, work)
    }

    fn talk<Work>(mut command: Command, work: Work) -> Tested
    where
        Work: FnOnce(&mut Game) -> Tested,
    {
        let mut process = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let input = process.stdin.take().ok_or("It has no input.")?;
        let output = process.stdout.take().ok_or("It has no output.")?;
        let output = BufReader::new(output);
        let mut game = Game { input, output };
        let worked = work(&mut game);
        // Without an input, it ends.
        drop(game);
        ended_well(process)?;
        worked
    }
}

fn ended_well(mut process: Child) -> Result<(), String> {
    let status = process.wait().map_err(|error| error.to_string())?;
    if status.success() {
        Ok(())
    } else {
        Err(format!("The program in C++ ended with {status}."))
    }
}

pub(crate) fn finished() -> Result<&'static Library, String> {
    FINISHED.as_ref().map_err(Clone::clone)
}

pub(crate) fn for_tests() -> Result<&'static Library, String> {
    FOR_TESTS.as_ref().map_err(Clone::clone)
}

/// The program in C++ while it runs.
pub(crate) struct Game {
    input: ChildStdin,
    output: BufReader<ChildStdout>,
}

impl Game {
    /// Send a request that can be anything, and return the answer as it is.
    pub(crate) fn send(&mut self, request: &[u8]) -> Result<String, Box<dyn Error>> {
        self.input.write_all(request)?;
        self.input.write_all(b"\n")?;
        let mut answer = String::new();
        self.output.read_line(&mut answer)?;
        if answer.is_empty() {
            return Err("The program in C++ stopped without an answer.".into());
        }
        Ok(answer.trim_end().to_owned())
    }

    /// Send a request, and return what is in `answer` or `problem`.
    fn ask(&mut self, request: &Value, expected: &str) -> Result<Value, Box<dyn Error>> {
        let text = self.send(request.to_string().as_bytes())?;
        let mut reply: Value = serde_json::from_str(&text)?;
        let inside = reply.get_mut(expected).map(Value::take);
        inside.ok_or_else(|| format!("{request} has no {expected}: {text}").into())
    }

    /// Send a request that has to work.
    pub(crate) fn answer(&mut self, request: &Value) -> Result<Value, Box<dyn Error>> {
        self.ask(request, "answer")
    }

    /// Send a request that has to be a problem.
    pub(crate) fn problem(&mut self, request: &Value) -> Result<Value, Box<dyn Error>> {
        self.ask(request, "problem")
    }
}

/// Compile `game.cpp`. `cc` finds the compiler of this computer, also the one from Microsoft, which is in no
/// list of folders.
fn build_program(library: &Library) -> Result<PathBuf, Box<dyn Error>> {
    let system = if cfg!(windows) {
        "pc-windows-msvc"
    } else {
        "unknown-linux-gnu"
    };
    let computer = format!("{ARCH}-{system}");
    let compiler = cc::Build::new()
        .cpp(true)
        .std("c++20")
        .target(&computer)
        .host(&computer)
        .opt_level(0)
        .debug(true)
        .warnings(true)
        .extra_warnings(true)
        .warnings_into_errors(true)
        .cargo_metadata(false)
        .try_get_compiler()?;
    let package = Path::new(PACKAGE);
    let folder = Path::new(env!("CARGO_TARGET_TMPDIR"));
    // Somebody else may be running the tests in this folder too, and nobody can write into a program that
    // runs. So each run writes a file of its own, and gives it the usual name in one step. Windows allows that
    // only while nobody runs the old one, so there, a second run at the same time fails.
    let new = format!("game-{}.exe", process::id());
    let mut command = compiler.to_command();
    // The compiler from Microsoft leaves files where it was started.
    command.current_dir(folder);
    command.arg(package.join("tests").join("cpp").join("game.cpp"));
    command.arg("-I").arg(package.join("include"));
    if compiler.is_like_msvc() {
        command.args(["/EHsc", &format!("/Fe:{new}")]);
        command.arg(library.beside("dll.lib"));
    } else {
        command.args(["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]);
        command.args(["-pthread", "-lxpired_adapter", "-o"]);
        command.arg(&new).arg("-L");
        command.arg(library.file().parent().ok_or("It is in no folder.")?);
    }
    if !command.status()?.success() {
        return Err("The program in C++ was not built. The compiler has said above why.".into());
    }
    let program = folder.join("game.exe");
    fs::rename(folder.join(new), &program)?;
    Ok(program)
}
