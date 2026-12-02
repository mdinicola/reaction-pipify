from datetime import timedelta
from typing import Annotated
from cyclopts import App, Parameter

from .config import AppConfig, Timestamp

app = App()


@app.default
def main(
   *,
    base_file: Annotated[
        str, 
        Parameter(alias="--base", help="File to use for the base video.  Usually the reaction video")
    ],
    pip_file: Annotated[
        str, 
        Parameter(alias="--pip", help="File to use for the overlay video.  " \
            "Usually the original video")
    ],
    output_file: Annotated[
        str, 
        Parameter(alias="-o", help="Name for the combined video file.  It will be output to the folder" \
            "defined in --source-dir")
    ],
    pip_start: Annotated[
        timedelta,
        Parameter(alias="--start", help="Time to start the overlay video.  Format is 'HH:MM:SS.mmm'")
    ],
    pip_end: Annotated[
        timedelta, 
        Parameter(alias="--end", help="Time to stop the overlay video.  Format is 'HH:MM:SS.mmm")
    ],
    app_config: Annotated[
       AppConfig, Parameter(name="*")
    ] = AppConfig()
) -> None:
    
    print(f'base file: {base_file}')
    print(f'pip file: {pip_file}')
    print(f'output file: {output_file}')
    
    pip_start_ts: Timestamp = Timestamp.from_timedelta(pip_start)
    print(pip_start_ts.text, pip_start_ts.seconds, pip_start_ts.ms)  

    pip_end_ts: Timestamp = Timestamp.from_timedelta(pip_end)
    print(pip_end_ts.text, pip_end_ts.seconds, pip_end_ts.ms)

    print(app_config)

if __name__ == "__main__":
  app()